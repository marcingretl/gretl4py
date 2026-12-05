import os
os.environ['GRETL4PY_VERBOSE'] = '1'
print('GRETL4PY_VERBOSE set to 1: all should be printed')
import gretl

gretl.set('force_decpoint', 'on')

# Report the installed version instead of asserting a historical version.
d = gretl.about(0)
print(f"Installed gretl4py version: {d['mod_ver']}")

os.environ.pop('GRETL4PY_VERBOSE', None)
