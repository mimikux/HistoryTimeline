#!/usr/bin/env python3
"""Read-only Cloudflare Pages API deployment checks for GitHub Actions."""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.parse
import urllib.request

PROJECT="history-timeline"
EXPECTED_DOMAIN="history-timeline-cfb.pages.dev"

def api(path):
    token=os.environ.get("CLOUDFLARE_API_TOKEN","")
    account=os.environ.get("CLOUDFLARE_ACCOUNT_ID","")
    if not token or not account:
        raise RuntimeError("Missing CLOUDFLARE_API_TOKEN or CLOUDFLARE_ACCOUNT_ID GitHub Actions secret")
    url="https://api.cloudflare.com/client/v4/accounts/"+urllib.parse.quote(account,safe="")+"/pages/projects/"+PROJECT+path
    request=urllib.request.Request(url,headers={"Authorization":"Bearer "+token,"Accept":"application/json","User-Agent":"HistoryAtlas-GitHub-Actions"})
    with urllib.request.urlopen(request,timeout=30) as response:
        payload=json.load(response)
    if not payload.get("success"):
        raise RuntimeError("Cloudflare API returned unsuccessful response")
    return payload.get("result")

def metadata(deploy):
    return ((deploy or {}).get("deployment_trigger") or {}).get("metadata") or {}

def ensure(condition,message):
    if not condition:raise RuntimeError(message)

def check_project(baseline_id=None):
    p=api("")
    ensure(p.get("name")==PROJECT,"Unexpected Cloudflare Pages project")
    ensure(p.get("subdomain")==EXPECTED_DOMAIN,"Production domain changed")
    ensure(p.get("production_branch")=="main","Production branch changed")
    canonical=p.get("canonical_deployment") or {}
    if baseline_id:
        ensure(canonical.get("id")==baseline_id,f"Production changed before migration. Expected {baseline_id}; actual {canonical.get('id')}. Stop, do not overwrite.")
    ensure(canonical.get("environment")=="production","Canonical is not a Production deployment")
    ensure(canonical.get("uses_functions") is True,"Canonical Pages Functions disabled")
    print("Read-only Pages control-plane check passed. Canonical ID:",canonical.get("id"))
    return p

def verify_deployment(branch,commit,environment,tries=10):
    for attempt in range(tries):
        deployments=api("/deployments?per_page=10")
        matches=[d for d in deployments if metadata(d).get("branch")==branch
                 and d.get("environment")==environment
                 and (not metadata(d).get("commit_hash") or metadata(d).get("commit_hash").lower()==commit.lower())]
        matches.sort(key=lambda d:d.get("created_on",""),reverse=True)
        if matches:
            d=api("/deployments/"+matches[0]["id"])
            stage=(d.get("latest_stage") or {}).get("status")
            if stage=="failure":raise RuntimeError(f"Cloudflare reported deployment failure for {branch}")
            if stage=="success":
                ensure(d.get("uses_functions") is True,"Deployed artifact lacks Pages Functions / advanced Worker")
                ensure(d.get("environment")==environment,f"Wrong deployment environment: {d.get('environment')}")
                ensure(metadata(d).get("branch")==branch,"Deployment branch mismatch")
                if environment=="production":
                    p=check_project()
                    ensure((p.get("canonical_deployment") or {}).get("id")==d.get("id"),"Production is not canonical")
                print(f"Verified {environment} deployment id={d.get('id')} branch={branch} uses_functions=true")
                print("Deployment URL:",d.get("url"))
                return
        if attempt<tries-1:time.sleep(5)
    raise RuntimeError(f"Unable to verify {environment} deployment on {branch}")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("preflight","preview","production"))
    parser.add_argument("--branch")
    parser.add_argument("--commit")
    parser.add_argument("--baseline-id")
    args=parser.parse_args()
    if args.mode=="preflight":
        check_project(args.baseline_id)
    else:
        ensure(bool(args.branch and args.commit),"Missing preview/production branch or commit")
        verify_deployment(args.branch,args.commit,args.mode)
