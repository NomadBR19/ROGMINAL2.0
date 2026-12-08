"""Spellbook and the optional form + essence crafting workshop."""
from ..core import rules as r
from ..core.gold_magic import block_reason as gold_block_reason
from ..core.services import fragment_cost, fragment_quote
from .widgets import GOLD,TEXT,MUTED,GREEN,RED,BLUE,PURPLE,RARITY


class MagicUI:
    def __init__(self):
        self.tab=0
        self.selected=0
        self.page=0
        self.form='trait'
        self.essence='braise'
        self.message=''
        self.pending=None

    def handle(self,value):
        if not isinstance(value,tuple): return False
        key=value[0]
        if key=='@magic_tab': self.tab=value[1]; self.selected=self.page=0
        elif key=='@magic_select': self.selected=value[1]
        elif key=='@magic_page': self.page=max(0,self.page+value[1]); self.selected=self.page*6
        elif key=='@form': self.form=value[1]; self.message=''
        elif key=='@essence': self.essence=value[1]; self.message=''
        else: return False
        return True

    def draw(self,ui,request):
        p=request.context['player']
        ui.panel((8,43,624,294),border=BLUE,style='tabs')
        ui.text('GRIMOIRE',23,55,BLUE,20)
        for i,(label,act) in enumerate([('Sac','i'),('Quêtes','j'),('Héros','c'),('Sorts','m')]):
            ui.button((301+i*79,51,74,24),label,('@window',act),skin=False)
        tabs=['Connus','Façonnés','Fragments']
        self.tab=min(self.tab,len(tabs)-1)
        for i,tab in enumerate(tabs): ui.button((22+i*199,83,193,25),tab,('@magic_tab',i),accent=BLUE if self.tab==i else None)
        if self.tab==2:
            self.fragments(ui,p)
            ui.button((503,305,113,25),'Fermer','q'); return
        favorites=r._favorite_spell_ids(p)
        source_ids=request.context.get('favs',favorites) if request.kind=='open_spell_favorites' else p.spell_scrolls
        entries=[]
        for i,sid in enumerate(source_ids):
            spell=r._spell_by_id(sid)
            if spell and (self.tab!=1 or sid.startswith('crafted_')):
                entries.append((i+1,spell))
        self.page=min(self.page,max(0,(len(entries)-1)//6))
        self.selected=min(self.selected,max(0,len(entries)-1))
        for i,(num,sp) in enumerate(entries[self.page*6:(self.page+1)*6]):
            label=('FAV · ' if sp.sid in favorites else '')+sp.name
            ui.button((22,117+i*27,275,24),label,('@magic_select',self.page*6+i),tip=r._spell_effect_details(sp,p),accent=RARITY.get(sp.rarity,TEXT) if self.selected==self.page*6+i else None,color=RARITY.get(sp.rarity,TEXT),skin=False)
        if entries:
            num,sp=entries[self.selected]
            color=RARITY.get(sp.rarity,BLUE)
            ui.panel((308,116,307,166))
            ui.animated_scroll(sp.rarity,(336,145),4)
            ui.text(sp.name,364,127,color,13,236)
            ui.text(sp.rarity+' · '+('FAÇONNÉ' if sp.sid.startswith('crafted_') else sp.kind),364,148,color,10,236)
            ui.text(f'Puissance {sp.power} · Coût {r._spell_slot_cost(sp)}',320,176,GOLD,11)
            ui.wrap(r._spell_effect_details(sp,p),320,198,278,size=11,max_lines=5)
            ui.button((309,289,99,25),'Lancer',str(num),enabled=r._spell_usable_in_context(sp.sid,'explore') and r._spell_can_pay(p,sp) and not gold_block_reason(p,sp.sid),tip=gold_block_reason(p,sp.sid))
            if request.kind=='open_spellbook':
                ui.button((413,289,97,25),'FAV actif' if sp.sid in favorites else '+ FAV',f'f{num}',accent=GOLD if sp.sid in favorites else None)
                ui.button((516,289,98,25),'Détruire',('@spell_delete',sp.name,f'd{num}'))
                ui.button((161,307,62,23),'Monter',f'r{num} {max(1,num-1)}',enabled=num>1)
                ui.button((229,307,67,23),'Baisser',f'r{num} {min(len(p.spell_scrolls),num+1)}',enabled=num<len(p.spell_scrolls))
        else:
            ui.wrap('Aucun sort dans cette catégorie. Le Sorcier propose de nouveaux parchemins.',38,137,240,MUTED)
        ui.pagination((22,282,275,23),self,len(entries),6,'@magic_page',
                      lambda delta:self.handle(('@magic_page',delta)))
        ui.button((22,308,131,23),'Renvoyer invoc.', 'r' if request.kind=='open_spell_favorites' else 'ri',enabled=bool(p.summon))
        ui.button((503,316,112,18),'Fermer','q')
        if self.pending:
            ui.buttons=[]
            ui.clear_pagination()
            ui.panel((100,105,440,145),border=RED)
            ui.wrap('Détruire le parchemin '+self.pending[0]+' ?',119,124,397,max_lines=3)
            ui.button((120,206,190,28),'Confirmer',('@spell_confirm',self.pending[1]))
            ui.button((320,206,200,28),'Annuler',('@spell_cancel',))

    def fragments(self,ui,p):
        entries=[]
        for stack in r._consumable_stacks(p):
            item=stack['item']
            if not item.effect.startswith('frag_'): continue
            existing=next((entry for entry in entries if entry[0]==item),None)
            if existing is None: entries.append([item,stack['qty']])
            else: existing[1]+=stack['qty']
        self.page=min(self.page,max(0,(len(entries)-1)//8))
        for i,(item,qty) in enumerate(entries[self.page*8:(self.page+1)*8]):
            x=24+(i%2)*300; y=116+(i//2)*43
            color=RARITY.get(item.rarity,TEXT)
            ui.panel((x,y,290,39),border=color)
            ui.text(item.name,x+9,y+5,color,12,272)
            ui.text(f'{item.rarity} · Quantité : {qty}',x+9,y+22,MUTED,10,272)
        if not entries:
            ui.wrap('Aucun fragment dans votre sac. Recyclez des équipements chez le maître d’armes pour en obtenir.',32,134,550,MUTED,12,max_lines=3)
        ui.text(f'Enchanteur : sorts (1–3 fragments) · Prochain bonus permanent : {fragment_cost(p)}.',26,289,MUTED,10,584)
        ui.pagination((24,305,275,25),self,len(entries),8,'@magic_page',
                      lambda delta:self.handle(('@magic_page',delta)))

    def permanents(self,ui,p):
        ui.panel((8,43,624,294),border=BLUE)
        ui.text('FRAGMENTS · BONUS PERMANENTS',24,55,BLUE,19)
        cost=fragment_cost(p)
        ui.text(f'Prochain bonus : {cost} fragments identiques. +1 au coût après chaque bonus.',24,84,MUTED,11)
        entries=[]
        for stack in r._consumable_stacks(p):
            item=stack['item']
            if item.effect.startswith('frag_') and item not in entries: entries.append(item)
        self.page=min(self.page,max(0,(len(entries)-1)//4))
        labels={'frag_atk_pct':'ATK','frag_def_pct':'résistance','frag_spell_pct':'dégâts des sorts','frag_crit_flat':'critique'}
        for i,item in enumerate(entries[self.page*4:self.page*4+4]):
            y=109+i*45
            qty=sum(s['qty'] for s in p.consumables if s['item']==item)
            amount=item.power[0] if isinstance(item.power,(tuple,list)) else item.power
            ui.text(f'{item.name} ×{qty}',24,y,RARITY.get(item.rarity,TEXT),12,325)
            ui.text(f'+{amount*100:g}% {labels.get(item.effect,"bonus")} / lot',24,y+17,MUTED,11,325)
            batches,spent=fragment_quote(p,qty,True)
            ui.button((358,y,116,30),f'Convertir {cost}',('@fragment_convert',item,False),enabled=qty>=cost)
            ui.button((481,y,132,30),f'{batches} bonus · {spent}',('@fragment_convert',item,True),enabled=batches>0,
                      tip=f'{batches} bonus pour {spent} fragments. Coût suivant : {cost+batches}.')
        if not entries: ui.wrap('Recyclez votre équipement chez le maître d’armes pour obtenir des fragments.',30,128,560)
        ui.button((24,304,140,25),'Retour','@workshop')
        ui.pagination((329,304,284,25),self,len(entries),4,'@magic_page',
                      lambda delta:self.handle(('@magic_page',delta)))

    def workshop(self,ui,p):
        from ..core import magic
        ui.panel((8,43,624,294),border=PURPLE)
        ui.text('L’ATELIER DES ESSENCES',24,55,PURPLE,20)
        ui.text('1  FORME',24,88,GOLD,12)
        for i,form in enumerate(('trait','orbe','nova')):
            ui.button((24+i*199,109,191,27),form.title(),('@form',form),accent=GOLD if self.form==form else None)
        ui.text('2  ESSENCE',24,149,GOLD,12)
        for i,essence in enumerate(('braise','givre','vide','stellaire')):
            ui.button((24+i*149,169,141,27),essence.title(),('@essence',essence),accent=BLUE if self.essence==essence else None)
        preview=magic.preview(p,self.form,self.essence)
        ui.animated_scroll(preview['rarity'],(63,253),7)
        ui.text(preview['name'],120,214,PURPLE,17,480)
        ui.text(f'{preview["rarity"]} · {preview["damage_min"]}-{preview["damage_max"]} dégâts · {preview["slot_cost"]} emplacement(s)',120,240,GOLD,11,487)
        ui.wrap(preview['description'],120,259,480,TEXT,11,max_lines=2)
        ui.text(f'Coût {preview["cost"]} fragment(s) · Disponibles {preview["available"]}',120,287,MUTED,11)
        ui.button((24,307,176,25),'Retour','@workshop')
        ui.button((403,307,212,25),'Déjà connu' if preview['known'] else 'Façonner','@craft',enabled=preview['can_craft'])
        if self.message:
            ui.panel((120,204,493,34),border=GOLD)
            ui.text(self.message,128,214,GOLD,11,477)
