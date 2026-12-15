"""Turn-based battle stage, spell/consumable picker and reward cards."""
import math
import pygame
from ..core import rules as r
from .widgets import GOLD, TEXT, MUTED, GREEN, RED, BLUE, PURPLE, RARITY
from .management import item_description, rarity_label, consumable_effect, item_effects


class CombatUI:
    def __init__(self):
        self.page=0
        self.identity=None
        self.last_action=0
        self.target_name='slime'
        self.detail=0
        self.consumable_request=None
        self.selected_consumable=None
        self.spell_request=None
        self.selected_spell=None
        self._last_click=None
        self._last_click_at=-1000
        self._stage_cache={}

    def _stage(self, ui, depth):
        """Return the static tiled battle backdrop without rebuilding it per frame."""
        theme=depth%3
        key=(id(ui.assets),ui.surface.get_size(),theme)
        stage=self._stage_cache.get(key)
        if stage is None:
            stage=pygame.Surface(ui.surface.get_size())
            stage.fill((13,16,27))
            tile=ui.assets.tile('floor',theme,2)
            for y in range(93,min(276,stage.get_height()),16):
                for x in range(0,stage.get_width(),16):
                    stage.blit(tile,(x,y))
            self._stage_cache[key]=stage
            if len(self._stage_cache)>6:
                self._stage_cache={key:stage}
        return stage

    def double_click(self,value,request,ticks):
        if (request.kind=='_cast_combat_spell' and request.mode=='choice'
                and isinstance(value,tuple) and value[0]=='@combat_spell'):
            identity=(id(request),value[1])
            repeated=self._last_click==identity and 0<=ticks-self._last_click_at<=350
            self._last_click,self._last_click_at=identity,ticks
            if repeated:
                self._last_click=None
                return self.spell_command(request,value[1])
            return None
        if (request.kind!='_use_combat_consumable' or request.mode!='choice'
                or not isinstance(value,tuple) or value[0]!='@combat_consumable'):
            self._last_click=None
            return None
        stacks=r._consumable_stacks(request.context['player'])
        index=value[1]
        if not 0<=index<len(stacks):
            self._last_click=None
            return None
        identity=(id(request),index,id(stacks[index]['item']))
        repeated=self._last_click==identity and 0<=ticks-self._last_click_at<=350
        self._last_click,self._last_click_at=identity,ticks
        if repeated:
            self._last_click=None
            return str(index+1)
        return None

    def draw(self,ui,request,presentation,elapsed):
        combat=presentation.combat
        if not combat:
            return
        p,m=combat['player'],combat['monster']
        ctx=request.context
        if 'mdef' in ctx:
            self.target_name=ctx['mdef']['id']
        ui.surface.blit(self._stage(ui,combat['depth']),(0,0))
        ui.panel((0,0,640,43))
        ui.text('VICTOIRE' if not m.is_alive() else 'AFFRONTEMENT',18,12,GOLD,19)
        ui.text(f'ÉTAGE {combat["depth"]}  ·  TOUR {ctx.get("turn_idx", "—")}',403,17,MUTED,11)
        ui.text(p.klass,102,68,GREEN,10)
        ui.text(combat['mname'],367,68,RED,10,253)
        ui.vitals(p,(102,79))
        ui.segmented_bar((367,83,210,7),m.hp,m.max_hp,RED,20)
        ui.text(f'{m.hp}/{m.max_hp} PV',432,96,TEXT,11)
        age=elapsed-self.last_action
        lunge=round(math.sin(min(1,max(0,age/.25))*math.pi)*18) if age<.25 else 0
        pygame.draw.ellipse(ui.surface,(8,10,16),(106,211,116,16))
        pygame.draw.ellipse(ui.surface,(8,10,16),(403,211,116,16))
        bob=round(math.sin(elapsed*4.3)*3)
        hero=ui.assets.sprite('mage' if p.mage_core else 'knight',12)
        hero=pygame.transform.rotate(hero,math.sin(elapsed*3.1)*2)
        guardian=m.name=='Boss Gardien de la Cloche'
        charge=guardian and ctx.get('guardian_charge',False)
        enemy_kind=('guardian_charge' if charge else 'guardian_combat') if guardian else self.target_name
        enemy=ui.assets.sprite(enemy_kind,12).copy()
        if not m.is_alive():
            death=min(1,max(0,age/.4))
            enemy=pygame.transform.rotate(enemy,-85*death)
            enemy.set_alpha(round(255-170*death))
        elif age<.10:
            enemy.fill((85,40,40),special_flags=pygame.BLEND_RGB_ADD)
        else:
            enemy=pygame.transform.rotate(enemy,math.sin(elapsed*3.7)*3)
        recoil=round(math.sin(min(1,max(0,age/.28))*math.pi)*13) if age<.28 else 0
        hero_rect = hero.get_rect(topleft=(118+lunge,122+bob))
        ui.surface.blit(hero,hero_rect)
        weapon = p.equipment.get('weapon')
        if weapon is not None:
            held = ui.assets.item(weapon,9,phase=ui.elapsed)
            grip = (hero_rect.centerx+round(hero_rect.width*.2),
                    hero_rect.bottom-round(hero_rect.height*.1))
            ui.surface.blit(held,held.get_rect(midbottom=grip))
        ui.surface.blit(enemy,(416+recoil,122-bob+(round(death*38) if not m.is_alive() else 0)))
        summon=combat.get('summon')
        if summon:
            sid=summon.get('sid',summon.get('id','slime')).replace('summon_','')
            if sid == 'afterimage':
                sid = 'afterimage_mage' if p.mage_core else 'afterimage_knight'
            count=max(1,int(summon.get('horde_count',1))) if sid=='horde' else 1
            for i in reversed(range(count)):
                ui.actor(sid,(100-i*min(23,86/max(1,count-1)),185) if sid=='horde' else (75,185),3 if sid=='horde' else 5,phase=1.7+i*.3)
            ui.text(f'{summon.get("name","Invocation")} {summon["hp"]} PV',35,222,BLUE,10,250)
        statuses=[]
        if ctx.get('poison_turns',0): statuses.append('POISON '+str(ctx['poison_turns']))
        state=ctx.get('combat_state',{})
        if state.get('enemy_weaken_turns'): statuses.append('ATK affaiblie')
        if state.get('enemy_def_shred_turns'): statuses.append('DEF brisée')
        ui.text(' · '.join(statuses),373,222,PURPLE,10,250)
        if charge and request.kind=='fight' and request.mode=='choice':
            ui.text('ONDE IMMINENTE · GARDE [5]',374,109,GOLD,11,245)
        if request.kind=='fight':
            from .status_effects import draw_effect_hud
            world=getattr(presentation,'world',None) or {}
            draw_effect_hud(ui,p,world.get('floor'),world.get('player_pos'),compact=True)
        footer=ui.panel((24,235,592,117))
        pygame.draw.line(ui.surface,(57,43,39),(footer.x+16,272),(footer.right-17,272))
        logs=(presentation.current_combat_logs() if hasattr(presentation,'current_combat_logs')
              else presentation.combat_logs)
        if not logs:
            logs=['Choisissez une action.' if m.is_alive() else 'Le butin vous appartient.']
        # A busy turn can contain the hero, invocation, poison, interception,
        # thorns and regeneration. Keep the complete turn visible by adapting
        # the feed typography instead of silently retaining only two lines.
        if len(logs)<=2:
            size,step,start=11,13,319 if len(logs)>1 else 325
        elif len(logs)<=5:
            size,step,start=9,11,287
        elif len(logs)<=8:
            size,step,start=8,9,278
        else:
            size,step,start=7,7,276
        visible=logs[-10:]
        for i,line in enumerate(visible):
            width=min(footer.w-32,ui.assets.font(size).size(line)[0])
            ui.text(line,footer.centerx-width//2,start+i*step,
                    TEXT if i==len(visible)-1 else MUTED,size,footer.w-32)
        ui.buttons=[]
        if request.kind=='fight' and request.mode=='choice':
            commands=[
                ('Attaquer','1','Une attaque physique. Un tour.'),
                ('Spéciale','2','Une frappe puissante qui coûte des PV.'),
                ('Sorts','3','Lancer un sort connu.'),
                ('Objet','4','Utiliser un consommable.'),
                ('Favoris','f','Sorts favoris.'),
                ('Fuir','q','50 % de chance de fuir. Une tentative ratée donne une riposte.')]
            if charge:
                commands[4]=('Garde','5','Consomme un tour et amortit l’onde de la cloche.')
            widths=[max(76,ui.assets.font(12).size(label)[0]+34) for label,_,_ in commands]
            gap=8
            x=footer.centerx-(sum(widths)+gap*(len(commands)-1))//2
            for (label,value,tip),width in zip(commands,widths):
                ui.action_button((x,242,width,28),label,value,
                                 tip=f'{tip} Raccourci : {value.upper()}.', emphasis=charge and value=='5')
                x+=width+gap
        elif request.kind=='fight' and request.mode=='ack':
            ui.button((footer.centerx-86,242,172,28),'Continuer', '')
        elif request.kind in ('_cast_combat_spell','_use_combat_consumable') and request.mode!='ack':
            self.picker(ui,request)
        else:
            return False
        return True

    def picker(self,ui,request):
        key=(request.kind,request.site)
        if key!=self.identity: self.page=0; self.identity=key
        p=request.context['player']
        is_spell=request.kind=='_cast_combat_spell'
        if is_spell:
            self.spell_picker(ui,request)
            return
        else:
            if self.consumable_request is not request:
                self.consumable_request=request
                self.selected_consumable=None; self.page=0; self._last_click=None
            entries=[(st['item'].name+f' ×{st["qty"]}',consumable_effect(st['item']),st['item']) for st in r._consumable_stacks(p)]
            self.page=min(self.page,max(0,(len(entries)-1)//5))
            ui.panel((72,70,496,276),border=GREEN)
            ui.text('CONSOMMABLES',88,82,GREEN,17)
            ui.text('Sélectionnez puis utilisez.',322,86,MUTED,10,230)
            for i,(label,effect,item) in enumerate(entries[self.page*5:self.page*5+5]):
                y=108+i*40
                index=self.page*5+i
                ui.button((88,y,464,37),'',('@combat_consumable',index),
                          tip=effect+' '+item.description+' Double-cliquez pour utiliser.',skin=False,
                          accent=GREEN if index==self.selected_consumable else None)
                ui.surface.blit(ui.assets.item(item,3,phase=ui.elapsed),(94,y+5))
                ui.text(label,129,y+4,RARITY.get(item.rarity,TEXT),12,411)
                ui.text(effect,129,y+21,MUTED,10,411)
            ui.pagination((88,316,262,23),self,len(entries),5,'@combat_page',
                          lambda delta:self.handle(('@combat_page',delta)))
            selected=self.selected_consumable
            valid=selected is not None and 0<=selected<len(entries)
            ui.button((357,316,89,23),'Utiliser',str(selected+1) if valid else '',enabled=valid,accent=GREEN)
            ui.button((453,316,99,23),'Annuler','q')
            return
    def spell_command(self,request,index=None):
        index=self.selected_spell if index is None else index
        choices=request.context.get('choices',[])
        if index is None or not 0<=index<len(choices):
            return None
        reason=r._combat_spell_block_reason(request.context['player'],choices[index],
                                           request.context.get('combat_state',{}))
        return None if reason else str(index+1)

    def spell_picker(self,ui,request):
        """Inspect every known combat spell before spending mana or a turn."""
        p=request.context['player']
        spells=[r._spell_by_id(sid) for sid in request.context.get('choices',[])]
        if self.spell_request is not request:
            self.spell_request=request
            self.page=0
            self._last_click=None
            self.selected_spell=next((i for i in range(len(spells))
                                      if self.spell_command(request,i)),0 if spells else None)
            self.page=(self.selected_spell or 0)//5
        self.page=min(self.page,max(0,(len(spells)-1)//5))
        ui.panel((18,38,604,306),(17,21,34),BLUE)
        ui.text('SORTS DE COMBAT',32,51,BLUE,19)
        left,limit=r._spell_casts_left(p),r._spell_cast_limit(p)
        ui.text(f'MANA {left}/{limit}',456,54,BLUE,13)
        ui.segmented_bar((456,74,147,5),left,limit,BLUE,min(12,limit))
        ui.text('Choisir · lire l’effet · lancer',32,83,MUTED,11)
        state=request.context.get('combat_state',{})
        for row,sp in enumerate(spells[self.page*5:self.page*5+5]):
            index=self.page*5+row
            if not sp: continue
            y=107+row*39
            reason=r._combat_spell_block_reason(p,sp.sid,state)
            color=RARITY.get(sp.rarity,BLUE)
            ui.button((32,y,268,36),'',('@combat_spell',index),
                      tip=reason or r._spell_effect_details(sp,p),skin=False,
                      accent=color if self.selected_spell==index else None)
            ui.surface.blit(ui.assets.scroll(sp.rarity,2),(39,y+9))
            ui.text(f'{index+1} {sp.name}',65,y+4,MUTED if reason else color,11,225)
            category=('Invocation' if sp.sid.startswith('summon_') or sp.sid=='call_of_dead'
                      else 'Soin' if sp.sid in ('mending','greater_mending') else 'Offensif')
            cost=r._spell_slot_cost(sp)
            ui.text(f'{category} · {cost} mana'+(' · indisponible' if reason else ''),
                    65,y+21,MUTED if reason else TEXT,9,225)
        ui.panel((315,107,291,192),(22,26,40),BLUE)
        index=self.selected_spell
        if index is not None and 0<=index<len(spells) and spells[index]:
            sp=spells[index]
            color=RARITY.get(sp.rarity,BLUE)
            ui.surface.blit(ui.assets.scroll(sp.rarity,4),(328,117))
            ui.wrap(sp.name,369,118,223,color,13,max_lines=2)
            ui.text(f'{sp.rarity} · {r._spell_slot_cost(sp)} mana',369,155,GOLD,11,223)
            details=r._spell_effect_details(sp,p).replace('Combat/Exploration • ', '').replace('Combat • ', '')
            details=details.replace(' • ','\n')
            ui.wrap(details,329,180,263,TEXT,11,max_lines=8)
            ui.hover_tip=details if pygame.Rect(315,107,291,192).collidepoint(ui.mouse) else ui.hover_tip
            reason=r._combat_spell_block_reason(p,sp.sid,state)
            command=self.spell_command(request)
            ui.text(reason or 'Prêt · lancer utilise un tour',32,300,RED if reason else GREEN,9,570)
            ui.button((315,312,173,24),'Lancer le sort',command or '',enabled=bool(command),accent=BLUE)
        else:
            ui.wrap('Aucun sort de combat connu.',329,144,263,MUTED,12,max_lines=4)
        ui.pagination((32,312,268,24),self,len(spells),5,'@combat_page',
                      lambda delta:self.handle(('@combat_page',delta)))
        ui.button((496,312,110,24),'Annuler','q')

    def treasure(self,ui,request):
        ui.buttons=[]
        ui.hover_tip=''
        ctx=request.context
        p=ctx['player']
        spell_offer=request.kind in ('mage_starter','open_sage_spell_offer')
        starter=request.kind=='mage_starter'
        choices=[r._spell_by_id(sid) for sid in ctx['picks']] if spell_offer else ctx['choices']
        ui.panel((8,43,624,294),border=GOLD)
        if spell_offer:
            ui.actor('mage' if starter else 'sage',(42,68),3)
        title='VOTRE PREMIER SORT' if starter else 'SORCIER — PARCHEMINS' if spell_offer else 'COFFRE DE BOSS' if ctx.get('chest_type')=='boss' else 'SALLE À CLÉ' if ctx.get('chest_type')=='locked' else 'TRÉSOR DÉCOUVERT'
        ui.text(title,65 if spell_offer else 24,57,GOLD,18)
        ui.text('Choisissez un parchemin pour commencer.' if starter else 'Une seule récompense à choisir.',24,84,MUTED,11)
        count=len(choices); width=596//count
        for i,item in enumerate(choices):
            x=22+i*width
            color=RARITY.get(item.rarity,TEXT)
            ui.panel((x,107,width-6,184),border=color)
            if isinstance(item,r.Spell):
                ui.animated_scroll(item.rarity,(x+21,128),3)
            else:
                ui.animated_item(item,(x+21,128),3,phase=i*.8)
            ui.wrap(item.name,x+40,116,width-55,color,11,max_lines=2)
            ui.enchantment_frame(item, (x+36,112,width-45,31))
            ui.wrap(rarity_label(item),x+9,147,width-18,color,8,max_lines=2)
            if isinstance(item,r.Spell):
                ui.wrap(r._spell_effect_details(item,p),x+9,177,width-24,TEXT,11,max_lines=6)
                ui.text(f'Coût : {r._spell_slot_cost(item)} charge(s)',x+9,265,MUTED,9,width-24)
            elif isinstance(item,r.Consumable):
                ui.wrap(item.description,x+9,170,width-24,TEXT,10,max_lines=7)
            else:
                equipped=p.equipment.get(item.slot)
                for j,(label,key) in enumerate([('PV','hp_bonus'),('ATK','atk_bonus'),('DEF','def_bonus'),('CRIT','crit_bonus'),('POUV','pouv')]):
                    stat=lambda it:(it.special or {}).get('pouv',0) if key=='pouv' else getattr(it,key)
                    value=stat(item)
                    delta=value-(stat(equipped) if equipped else 0)
                    fmt=lambda n:f'{n*100:+.0f}%' if key=='crit_bonus' else f'{n:+g}'
                    ui.text(label+' '+fmt(value),x+9,167+j*13,TEXT,10,width-59)
                    ui.text(fmt(delta) if delta else '—',x+width-48,167+j*13,GREEN if delta>0 else RED if delta<0 else MUTED,11,40)
                effects=item_effects(item)
                ui.wrap(effects,x+9,236,width-24,color,10,max_lines=4)
            if pygame.Rect(x,107,width-6,184).collidepoint(ui.mouse):
                ui.hover_tip=item_description(item,p)
            ui.button((x,296,width-6,28),f'{i+1} Choisir',str(i+1),tip=item_description(item,p),accent=color)
        if not starter:
            ui.button((505,55,109,25),'Refuser' if spell_offer else 'Ignorer (+XP)','q')

    def handle(self,value):
        if isinstance(value,tuple) and value[0]=='@combat_spell':
            self.selected_spell=value[1]; return True
        if isinstance(value,tuple) and value[0]=='@combat_consumable':
            self.selected_consumable=value[1]; return True
        if isinstance(value,tuple) and value[0]=='@combat_page':
            self.page=max(0,self.page+value[1])
            self.selected_consumable=None; self._last_click=None
            if self.spell_request is not None:
                self.selected_spell=self.page*5
            return True
        return False
