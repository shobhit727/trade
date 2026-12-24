import time,cProfile,pstats,sys,runpy
sys.argv=['h.py','nse','200']
t=time.time(); cProfile.run("runpy.run_path(str(__import__('pathlib').Path('h.py').resolve()), run_name='__main__')",'data/prof'); print(time.time()-t)
pstats.Stats('data/prof').sort_stats('tottime').print_stats(8)
