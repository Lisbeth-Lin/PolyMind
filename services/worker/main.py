import time
from packages.polymind_core.store import uid
from packages.polymind_core.runtime import work_once

def main():
    worker=uid()
    while True:
        if not work_once(worker):time.sleep(.3)
if __name__=='__main__':main()
