"""Inventory, merchant, character and journal: direct domain-object views."""
import pygame
from ..core import rules as r
from .widgets import GOLD, TEXT, MUTED, GREEN, RED, BLUE, PURPLE, RARITY, clean


def rarity_label(item):
    from ..core.enchantments import bonuses
    return item.rarity.upper()+(' MAGIQUE' if isinstance(item,r.Item) and r.is_magic_item(item) else '')+(' ENCHANTÉ' if bonuses(item) else '')


def consumable_effect(item):
    if item.effect.startswith('frag_'): return r._fragment_consumable_effect_text(item)
    if item.effect in ('heal','heal_ultra'): return f'Restaure {item.power} PV.'
    if item.effect=='restore_spell_slots': return f'Restaure {item.power} emplacement(s) de magie.'
    if item.effect in ('buff_atk','buff_atk_ultra'):
        return f'+{item.power} ATK pendant {4 if item.effect.endswith("ultra") else 3} tours.'
    if item.effect=='summon_full_heal': return 'Restaure tous les PV de votre invocation.'
    if item.effect=='flee': return 'Permet de fuir le combat.'
    return item.description


def item_effects(item):
    from ..core.enchantments import describe
    return describe({key:value for key,value in (item.special or {}).items()
                     if not key.startswith('_')}) or 'Aucun effet'


def item_description(item, player, compare=True):
    if isinstance(item,r.Spell):
        return r._spell_effect_details(item,player)+'\nParchemin : apprend ce sort. Déjà connu : restaure une charge.'
    if isinstance(item,r.Consumable):
        return f'{item.description}\nPuissance : {item.power}\n{r._fragment_consumable_effect_text(item) if item.effect.startswith("frag_") else item.effect}'
    effects=item_effects(item)
    innate=(item.special or {}).get('_innate')
    if innate:
        from ..core.enchantments import bonuses, describe
        effects='Magie innée : '+describe(innate)+'\nEnchantement : '+(describe(bonuses(item)) or 'Aucun')
    comparison=f'\nCOMPARAISON\n{r.preview_delta(player,item)}' if compare else ''
    return f'{r.item_stats_text(item)}{comparison}\nEFFETS\n{effects}\n{item.description}'


class Management:
    kinds={'open_inventory','open_shop','journal','open_stats_interface','open_recycling_workshop'}

    def __init__(self):
        self.kind=None
        self.tab=0
        self.selected=0
        self.page=0
        self.detail_page=0
        self.recycle=set()
        self.sale=set()
        self.entries=[]
        self.pending=None
        self.tabs=[]
        self.details=False
        self._last_click=None
        self._last_click_at=-1000

    def double_click(self,value,request,ticks):
        allowed=request.kind=='open_inventory' or (request.kind=='open_shop' and self.tab in (0,1,2))
        if not allowed or not isinstance(value,tuple) or value[0]!='@select' or not 0<=value[1]<len(self.entries):
            self._last_click=None
            return None
        identity=(request.kind,self.tab,value[1],id(self.entries[value[1]][1]))
        repeated=self._last_click==identity and 0<=ticks-self._last_click_at<=350
        self._last_click,self._last_click_at=identity,ticks
        if not repeated or not 0<=value[1]<len(self.entries): return None
        self._last_click=None
        _,item,num,_=self.entries[value[1]]
        if request.kind=='open_shop': return str(num) if self.tab==0 else f'v{num}' if self.tab==1 else f'vc{num}'
        return f'e{num}' if self.tab==0 else f'uc{num}' if self.tab==1 else 'u'+item.slot

    def accepts(self,request):
        return request.kind in self.kinds and (request.kind in ('journal','open_stats_interface') or request.mode!='ack') and not (request.kind=='open_recycling_workshop' and request.site!=1658)

    def handle(self,value):
        if not isinstance(value,tuple):
            return False
        action=value[0]
        if action=='@tab':
            self.tab=value[1]; self.selected=self.page=self.detail_page=0
        elif action=='@select':
            self.selected=value[1]; self.detail_page=0; self.details=False
        elif action=='@page':
            self.page=max(0,self.page+value[1]); self.selected=self.page*7
        elif action=='@detail':
            self.detail_page=max(0,self.detail_page+value[1])
        elif action=='@recycle_toggle':
            idx=value[1]
            if idx in self.recycle: self.recycle.remove(idx)
            else: self.recycle.add(idx)
        elif action=='@recycle_pick':
            self.selected=value[1]; self.detail_page=0; self.details=False
            self.recycle.symmetric_difference_update({value[2]})
        elif action=='@recycle_all':
            available={entry[2] for entry in self.entries}
            self.recycle=set() if self.recycle==available else available
        elif action=='@sell_toggle':
            idx=value[1]
            if idx in self.sale: self.sale.remove(idx)
            else: self.sale.add(idx)
        elif action=='@sell_pick':
            self.selected=value[1]; self.detail_page=0; self.details=False
            self.sale.symmetric_difference_update({value[2]})
        elif action=='@sell_all':
            available={entry[2] for entry in self.entries}
            self.sale=set() if self.sale==available else available
        elif action=='@confirm_action':
            self.pending=(value[1],value[2])
        elif action=='@cancel_action':
            self.pending=None
        elif action=='@item_details':
            self.details=not self.details
        else:
            return False
        return True

    def prepare(self,request):
        if request.kind!=self.kind:
            self.kind=request.kind; self.tab=self.selected=self.page=self.detail_page=0
            self.recycle=set(); self.sale=set(); self.pending=None

    def draw(self,ui,request,presentation):
        self.prepare(request)
        p=request.context['player']
        titles={'open_inventory':'INVENTAIRE','open_shop':'MARCHAND','journal':'JOURNAL','open_stats_interface':'PERSONNAGE','open_recycling_workshop':'RECYCLAGE'}
        ui.panel((8,43,624,294),border=GOLD,style='tabs')
        title_x=64 if request.kind=='open_inventory' else 22
        if request.kind=='open_inventory': ui.hero(p,(33,62),3)
        ui.text(titles[request.kind],title_x,54,GOLD,19)
        if request.kind in ('open_inventory','journal','open_stats_interface'):
            for i,(label,act) in enumerate([('Sac','i'),('Quêtes','j'),('Héros','c'),('Sorts','m')]):
                current={'open_inventory':'i','journal':'j','open_stats_interface':'c'}[request.kind]
                ui.button((301+i*79,51,74,24),label,('@window',act),skin=False,accent=GOLD if act==current else None)
        else:
            ui.text(f'{p.gold} OR',526,60,GOLD,13)
        if request.kind=='journal':
            self.journal(ui,p)
        elif request.kind=='open_stats_interface':
            self.character(ui,p,presentation)
        else:
            self.items(ui,p,request)
        if self.pending:
            ui.buttons=[]
            ui.clear_pagination()
            label,command=self.pending
            ui.panel((100,105,440,147),border=RED)
            ui.text('CONFIRMER',117,122,RED,18)
            ui.wrap(label,117,151,404,max_lines=3)
            ui.button((118,210,190,28),'Confirmer',('@execute_confirm',command))
            ui.button((319,210,200,28),'Annuler',('@cancel_action',))

    def tabbar(self,ui,labels):
        self.tabs=labels
        width=596//max(1,len(labels))
        for i,label in enumerate(labels):
            ui.button((22+i*width,83,width-4,25),label,('@tab',i),accent=GOLD if self.tab==i else None)

    def item_detail(self,ui,item,p,subtitle=''):
        color=RARITY.get(item.rarity,TEXT)
        detail_rect=ui.panel((306,116,312,169),border=color)
        ui.surface.blit(ui.assets.item(item,3,phase=ui.elapsed),(319,128))
        ui.text(item.name,354,128,color,13,252)
        ui.enchantment_frame(item, (350,124,256,21))
        if detail_rect.collidepoint(ui.mouse):
            ui.hover_tip=item_description(item,p,subtitle!='Équipé')
            ui.hover_owner=('inventory_item',id(item))
        ui.wrap(rarity_label(item),354,148,150,color,9,max_lines=2)
        if subtitle.endswith(' or'):
            ui.text(subtitle,513,148,GOLD,11,92)
        if not self.details:
            if isinstance(item,r.Consumable):
                ui.wrap(item.description,321,179,278,TEXT,12,max_lines=3)
                ui.text(subtitle,321,229,GOLD,12,277)
            else:
                equipped=p.equipment.get(item.slot)
                removing=subtitle=='Équipé'
                rows=[('PV','hp_bonus'),('ATK','atk_bonus'),('DEF','def_bonus'),('CRIT','crit_bonus'),('POUV','pouv')]
                ui.text('BONUS APPORTÉS' if removing else 'OBJET',397,174,MUTED,9)
                if not removing: ui.text('SI ÉQUIPÉ',504,174,MUTED,9)
                for i,(label,key) in enumerate(rows):
                    stat=lambda it:(it.special or {}).get('pouv',0) if key=='pouv' else getattr(it,key)
                    value=stat(item)
                    delta=value-(stat(equipped) if equipped else 0)
                    fmt=lambda n: f'{n*100:+.0f}%' if key=='crit_bonus' else f'{n:+g}'
                    y=188+i*14
                    ui.text(label,321,y,MUTED,12)
                    ui.text(fmt(value),397,y,TEXT,12)
                    if not removing: ui.text(fmt(delta) if delta else '—',526,y,GREEN if delta>0 else RED if delta<0 else MUTED,13)
                effect=item_effects(item)
                ui.text(effect,321,258,color,10,224)
            ui.button((575,255,30,22),'?',('@item_details',),tip=item_description(item,p,subtitle!='Équipé'),skin=False)
            return
        lines=[]
        for paragraph in item_description(item,p,subtitle!='Équipé').split('\n'):
            current=''
            for word in paragraph.split():
                if ui.assets.font(11).size(current+' '+word)[0]>282:
                    lines.append(current); current=word
                else: current=(current+' '+word).strip()
            lines.append(current)
        count=6
        self.detail_page=min(self.detail_page,max(0,(len(lines)-1)//count))
        for i,line in enumerate(lines[self.detail_page*count:(self.detail_page+1)*count]):
            ui.text(line,318,172+i*14,TEXT,11,284)
        ui.pagination((379,257,229,23),self,len(lines),count,'@detail',
                      lambda delta:self.handle(('@detail',delta)),attribute='detail_page',
                      wheel_rect=(306,116,312,169))
        ui.button((318,257,58,23),'Retour',('@item_details',),skin=False)

    def list_rows(self,ui,entries,multi=False,selection=None,pick_action='@recycle_pick',player=None):
        selection=self.recycle if selection is None else selection
        self.entries=entries
        max_page=max(0,(len(entries)-1)//7)
        self.page=min(self.page,max_page)
        self.selected=min(self.selected,max(0,len(entries)-1))
        for i,entry in enumerate(entries[self.page*7:(self.page+1)*7]):
            idx=self.page*7+i
            label,obj,*_=entry
            color=RARITY.get(getattr(obj,'rarity','Commun'),TEXT)
            command=(pick_action,idx,entry[2]) if multi else ('@select',idx)
            offset=19 if multi else 0
            # The hero sheet's hover card is the reference here: expose every
            # enchantment/effect without recalculating equipment comparisons
            # for every row and every frame.
            tip=item_description(obj,player,compare=False) if player is not None and hasattr(obj,'rarity') else getattr(obj,'description','')
            ui.button((22,116+i*24,274,22),('       ' if multi else '    ')+label,command,tip=tip,accent=color if self.selected==idx else None,color=color,skin=False)
            if multi:
                box=pygame.Rect(29,121+i*24,12,12)
                pygame.draw.rect(ui.surface,GOLD if entry[2] in selection else MUTED,box,1)
                if entry[2] in selection: pygame.draw.rect(ui.surface,GOLD,box.inflate(-6,-6))
            pygame.draw.rect(ui.surface,color,(23,119+i*24,3,16))
            if hasattr(obj,'rarity'):
                ui.surface.blit(ui.assets.item(obj,2,phase=ui.elapsed),(30+offset,119+i*24))
                ui.enchantment_frame(obj, (22,116+i*24,274,22))
        if not entries:
            ui.text('Rien pour le moment.',34,139,MUTED)
        ui.pagination((22,288,274,22),self,len(entries),7,'@page',
                      lambda delta:self.handle(('@page',delta)),wheel_rect=(22,116,274,194))

    def items(self,ui,p,request):
        shop=request.kind=='open_shop'
        recycle=request.kind=='open_recycling_workshop'
        sale=shop and self.tab==1
        tabs=['Stock','Vendre','Potions','Services'] if shop else ['Sélection','Reliquats'] if recycle else [f'Objets {len(p.inventory)}',f'Utilisables {r._consumable_slots_used(p)}','Équipement']
        self.tab=min(self.tab,len(tabs)-1)
        self.tabbar(ui,tabs)
        entries=[]
        if shop and self.tab==0:
            for i,item in enumerate(request.context['stock']):
                price=round(r.price_of(item)*request.context['price_mult'])
                entries.append((f'{item.name}  · {price} or',item,i+1,price))
        elif shop and self.tab==3:
            self.shop_services(ui,p,request)
            return
        elif recycle and self.tab==1:
            ui.wrap('Les objets communs produisent un fragment pour trois objets. Le reliquat est conservé.\n\nReliquats : '+str(p.recycle_remainders)+'\n\nLes autres raretés produisent les fragments définis par les règles originales.',30,125,545)
            ui.button((503,303,112,24),'Fermer','q'); return
        elif (not shop and self.tab==0) or (shop and self.tab==1):
            for i,item in enumerate(p.inventory):
                if recycle:
                    from ..core.services import recyclable
                    if not recyclable(item):
                        continue
                label=item.name
                # Only the selected sale price is displayed. Pricing the whole
                # unlimited bag every frame makes large inventories stutter.
                entries.append((label,item,i+1,0))
        elif (shop and self.tab==2) or (not shop and self.tab==1):
            for i,st in enumerate(r._consumable_stacks(p)):
                entries.append((f'{st["item"].name} ×{st["qty"]}',st['item'],i+1,st['qty']))
        else:
            for i,(slot,item) in enumerate(p.equipment.items()):
                if item: entries.append((slot+' : '+item.name,item,i+1,0))
        if recycle: self.recycle.intersection_update(entry[2] for entry in entries)
        if sale: self.sale.intersection_update(entry[2] for entry in entries)
        selection=self.recycle if recycle else self.sale
        self.list_rows(ui,entries,multi=recycle or sale,selection=selection,
                       pick_action='@recycle_pick' if recycle else '@sell_pick',player=p)
        if recycle:
            ui.button((22,314,102,20),'Décocher' if len(self.recycle)==len(entries) and entries else 'Tout cocher',('@recycle_all',),enabled=bool(entries),tip='Cocher ou décocher tous les objets, sur toutes les pages. Cliquez sur les lignes pour sélectionner plusieurs objets.')
            ui.text(f'{len(self.recycle)} sélectionné(s)',139,319,GOLD,10,157)
        elif sale:
            ui.button((22,314,102,20),'Décocher' if len(self.sale)==len(entries) and entries else 'Tout cocher',('@sell_all',),enabled=bool(entries),tip='Cocher ou décocher tous les objets, sur toutes les pages.')
            total=sum(r._sell_value(p.inventory[index-1]) for index in self.sale
                      if 0 < index <= len(p.inventory))
            ui.text(f'{len(self.sale)} sélectionné(s) · {total} or',139,319,GOLD,10,157)
        if entries:
            label,item,num,amount=entries[self.selected]
            if shop and self.tab==1:
                amount=r._sell_value(item)
            subtitle=f'{amount} or' if shop and self.tab<2 else f'Quantité : {amount}' if isinstance(item,r.Consumable) else 'Équipé' if self.tab==2 else 'Dans votre sac'
            self.item_detail(ui,item,p,subtitle)
            actions=[]
            if shop:
                if self.tab==0: actions=[('Acheter',str(num))]
                elif self.tab==1:
                    command='vs:'+','.join(str(index) for index in sorted(self.sale))
                    total=sum(r._sell_value(p.inventory[index-1]) for index in self.sale
                              if 0 < index <= len(p.inventory))
                    actions=[('Décocher' if num in self.sale else 'Cocher',('@sell_toggle',num)),
                             ('Vendre 1',f'v{num}'),
                             (f'Vendre ({len(self.sale)}) · {total} or',
                              ('@confirm_action',f'Vendre {len(self.sale)} objet(s) pour {total} or ?',command) if self.sale else '')]
                else: actions=[('Vendre 1',f'vc{num}'),('Vendre pile',f'vcm{num}')]
            elif recycle:
                actions=[('Décocher' if num in self.recycle else 'Cocher',('@recycle_toggle',num)),(f'Recycler ({len(self.recycle)})',','.join(str(x) for x in sorted(self.recycle)))]
            elif self.tab==0:
                actions=[('Équiper',f'e{num}'),('Jeter',('@confirm_action',f'Jeter {item.name} ?',f'd{num}'))]
            elif self.tab==1:
                actions=[('Utiliser',f'uc{num}'),('Tout utiliser',f'ucm{num}'),('Jeter pile',('@confirm_action',f'Jeter la pile de {item.name} ?',f'dcm{num}'))]
                from ..core.favorites import is_consumable_favorite
                ui.button((483,227,122,21),'FAV actif' if is_consumable_favorite(p,item) else '+ FAV',('@favorite_consumable',item),accent=GOLD,skin=False)
            elif self.tab==2:
                actions=[('Déséquiper','u'+item.slot)]
            for i,(label,command) in enumerate(actions):
                width=302//len(actions)
                ui.button((306+i*width,289,width-4,25),label,command,enabled=command!='')
        elif request.kind=='open_inventory':
            ui.hero(p,(457,179),8)
            ui.text('Chaque objet raconte une descente.',319,231,MUTED,10)
        ui.button((503,316,112,18),'Fermer','q')

    def shop_services(self,ui,p,request):
        ctx=request.context
        ui.panel((22,117,274,163),border=GOLD)
        ui.surface.blit(ui.assets.sprite('key',5),(37,133))
        ui.text('CLÉ NORMALE',89,133,GOLD,15,195)
        ui.wrap('Ouvre une salle à clé simple.\nUn coffre et des piles d’or vous y attendent.',36,187,246,TEXT,11,max_lines=4)
        ui.button((36,246,246,25),f'Acheter · {ctx["normal_key_price"]} or' if ctx['normal_key_stock']>0 else 'Clé épuisée', 'k',enabled=ctx['normal_key_stock']>0 and p.gold>=ctx['normal_key_price'])
        ui.panel((308,117,307,163),border=BLUE)
        if ctx.get('shop_spell_sid'):
            spell=r._spell_by_id(ctx['shop_spell_sid'])
            ui.animated_scroll(spell.rarity,(337,145),4)
            price=round(r._spell_scroll_price(spell,ctx['depth'])*ctx['price_mult'])
            ui.wrap(spell.name,364,129,237,BLUE,13,max_lines=2)
            ui.wrap(r._spell_effect_details(spell,p),321,170,278,TEXT,10,max_lines=5)
            ui.button((321,246,280,25),f'Acheter le parchemin · {price} or','p',enabled=p.gold>=price,tip=r._spell_effect_details(spell,p))
        else:
            ui.wrap('Aucun parchemin disponible.',364,139,237,MUTED,12,max_lines=2)
        if getattr(p,'streamlined',False) and 'village' in ctx.get('shop_label','').lower() and not p.village_casino_unlocked:
            ui.button((22,291,350,25),'Installer le casino · 500 or','b')
        ui.button((503,303,112,24),'Fermer','q')

    def journal(self,ui,p):
        self.tabbar(ui,['Actives','Terminées'])
        quests=p.quests_done if self.tab else p.quests_active
        labels={'slay':'Chasse','survive':'Survie','milestone_boss':'Gardien'}
        entries=[(f'{labels.get(q.type,q.type)} · {q.target}',q) for q in quests]
        self.list_rows(ui,entries)
        if entries:
            q=entries[self.selected][1]
            ui.text(f'{labels.get(q.type,q.type).upper()} · {q.target}',318,124,GOLD,15,286)
            ui.wrap('\n'.join(r.quest_lore_lines(q)),318,151,286,size=11,max_lines=5)
            ui.bar((318,229,282,7),q.progress,q.amount,GREEN)
            ui.text(f'{q.progress} / {q.amount}',318,245,GREEN)
            ui.text(f'+{q.reward_xp} XP   +{q.reward_gold} OR',318,266,GOLD)
            ui.text(f'{q.giver_name} · '+('Village' if q.giver_floor<0 else f'Étage {q.giver_floor}'),318,287,MUTED,11)
        ui.button((503,308,112,24),'Fermer','')

    def character(self,ui,p,presentation):
        from .character import draw_character
        draw_character(ui,p,presentation,self)
