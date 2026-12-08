"""One coherent visual theme per dungeon floor; no gameplay RNG consumed."""
BIOMES=(
    {'id':'stone','name':'Salles de pierre','tiles':0,'plants':False,'patch':None},
    {'id':'snow','name':'Galeries gelées','tiles':1,'plants':False,'patch':'ice'},
    {'id':'overgrown','name':'Jardins enfouis','tiles':0,'plants':True,'patch':'water'},
    {'id':'lava','name':'Ruines volcaniques','tiles':3,'plants':False,'patch':'lava'},
    {'id':'ruins','name':'Ruines désertes','tiles':3,'plants':False,'patch':None},
    {'id':'terracotta','name':'Salles de terre cuite','tiles':4,'plants':False,'patch':None,'decor':'stone'},
    {'id':'ivory','name':'Cryptes d’ivoire','tiles':5,'plants':False,'patch':'ice','decor':'snow'},
    {'id':'emerald','name':'Jardins d’émeraude','tiles':6,'plants':True,'patch':'water','decor':'overgrown'},
)


def profile(floor):
    wanted=getattr(floor,'biome',None)
    return next((b for b in BIOMES if b['id']==wanted),BIOMES[max(0,int(getattr(floor,'depth',0)))%len(BIOMES)])
