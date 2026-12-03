import argparse,getpass
from sqlalchemy import select,insert
from packages.polymind_core.store import *
from services.api.main import ph

def main():
    p=argparse.ArgumentParser();p.add_argument('email');a=p.parse_args();password=getpass.getpass('Password (12+ chars): ')
    if len(password)<12:raise SystemExit('password too short')
    with tx() as c:
        c.execute(insert(users).values(id=uid(),email=a.email.lower(),password=ph.hash(password)))
if __name__=='__main__':main()
