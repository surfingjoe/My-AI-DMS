import os
import sys
import unittest

with open(os.environ['RUN']+'/network','w',buffering=1) as log:
    def audit(event,args):
        if event.startswith('socket.'):
            print(event,args,file=log)
    sys.addaudithook(audit)
    print('Python socket audit active',file=log)
    suite = unittest.defaultTestLoader.discover('tests')
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
