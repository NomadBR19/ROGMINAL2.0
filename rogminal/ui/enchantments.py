"""One workshop window for extracting and transferring equipment bonuses."""
import pygame
from ..core import enchantments as domain, rules
from .widgets import GOLD, TEXT, MUTED, BLUE, RARITY


class EnchantmentsUI:
    def __init__(self):
        self.mode=0
        self.selected=0
        self.page=0
        self.rune=0
        self.rune_page=0
        self.entries=[]
        self.message=''
        self.selection=set()

    def handle(self, value, player):
        if not isinstance(value,tuple) or not value[0].startswith('@rune_'):
            return False
        action=value[0]
        if action=='@rune_mode':
            self.mode=value[1]; self.selected=self.page=0; self.message=''; self.selection.clear()
        elif action=='@rune_item':
            self.selected=value[1]
            if self.mode==0 and self.selected<len(self.entries):
                location,item=self.entries[self.selected]
                if domain.bonuses(item): self.selection.symmetric_difference_update({location})
        elif action=='@rune_all':
            eligible={location for location,item in self.entries if domain.bonuses(item)}
            self.selection=set() if self.selection==eligible else eligible
        elif action=='@rune_page':
            self.page=max(0,self.page+value[1]); self.selected=self.page*6
        elif action=='@rune_select': self.rune=value[1]
        elif action=='@rune_list_page':
            self.rune_page=max(0,self.rune_page+value[1]); self.rune=self.rune_page*2
        elif action in ('@rune_extract','@rune_apply') and self.entries:
            location=self.entries[self.selected][0]
            if action=='@rune_extract':
                locations=[key for key,_ in self.entries if key in self.selection]
                ok,self.message=domain.extract_many(player,locations)
                if ok: self.selection.clear()
            else: ok,self.message=domain.apply(player,location,self.rune)
        return True

    def draw(self, ui, player):
        ui.panel((18,35,604,294),border=BLUE,style='tabs')
        ui.text('ENCHANTEMENTS',32,47,BLUE,18)
        ui.text('Bonus transférables · extraction gratuite',258,52,MUTED,11)
        for i,label in enumerate(('Extraire un bonus','Appliquer une rune')):
            ui.button((32+i*294,77,282,27),label,('@rune_mode',i),accent=GOLD if self.mode==i else None)
        self.entries=domain.equipment(player)
        self.selection.intersection_update(location for location,item in self.entries if domain.bonuses(item))
        self.page=min(self.page,max(0,(len(self.entries)-1)//6))
        self.selected=min(self.selected,max(0,len(self.entries)-1))
        for i,(location,item) in enumerate(self.entries[self.page*6:self.page*6+6]):
            index=self.page*6+i
            color=RARITY.get(item.rarity,TEXT)
            ui.button((32,114+i*25,278,23),('       ' if self.mode==0 else '    ')+item.name,('@rune_item',index),color=color,
                      accent=color if index==self.selected else None,skin=False,
                      tip=('Équipé · ' if location[0]=='equipment' else 'Sac · ')+rules.effect_str(item.special))
            if self.mode==0:
                box=pygame.Rect(37,120+i*25,12,12)
                pygame.draw.rect(ui.surface,GOLD if location in self.selection else MUTED,box,1)
                if location in self.selection: pygame.draw.rect(ui.surface,GOLD,box.inflate(-6,-6))
            ui.surface.blit(ui.assets.item(item,2,phase=ui.elapsed),(55 if self.mode==0 else 36,117+i*25))
            ui.enchantment_frame(item, (32,114+i*25,278,23))
        if not self.entries: ui.text('Aucun équipement.',40,130,MUTED,12)
        ui.pagination((32,268,278,22),self,len(self.entries),6,'@rune_page',
                      lambda delta:self.handle(('@rune_page',delta),player),
                      wheel_rect=(32,114,278,176))
        if self.mode==0:
            eligible={location for location,item in self.entries if domain.bonuses(item)}
            ui.button((32,297,102,23),'Décocher' if self.selection==eligible and eligible else 'Tout cocher',('@rune_all',),enabled=bool(eligible),tip='Cocher ou décocher tous les objets enchantés, sur toutes les pages.')
        ui.panel((322,113,284,177))
        item=self.entries[self.selected][1] if self.entries else None
        if self.mode==0:
            ui.text('ENCHANTEMENT RÉCUPÉRABLE',333,123,BLUE,11)
            ui.wrap(domain.describe(domain.bonuses(item)) if item and domain.bonuses(item) else 'Aucun bonus extractible.',333,145,260,TEXT,12,max_lines=3)
            ui.wrap('Cochez plusieurs objets, même sur plusieurs pages. Stats, +n et malédictions conservés.',333,192,260,MUTED,11,max_lines=3)
            ui.button((333,256,262,25),f'Désenchanter ({len(self.selection)})',('@rune_extract',),enabled=bool(self.selection))
        else:
            runes=getattr(player,'enchantments',[])
            self.rune_page=min(self.rune_page,max(0,(len(runes)-1)//2))
            self.rune=min(self.rune,max(0,len(runes)-1))
            ui.text(f'RUNES DISPONIBLES : {len(runes)}',333,122,BLUE,11)
            for i,rune in enumerate(runes[self.rune_page*2:self.rune_page*2+2]):
                index=self.rune_page*2+i
                label=domain.describe(rune['bonuses'])
                ui.button((333,141+i*27,262,24),label,('@rune_select',index),
                          tip=rune['name']+' : '+label,accent=GOLD if index==self.rune else None,skin=False)
            if not runes: ui.wrap('Désenchantez un objet pour récupérer sa rune.',333,149,260,MUTED,12,max_lines=3)
            if runes: ui.wrap(domain.describe(runes[self.rune]['bonuses']),333,197,260,TEXT,11,max_lines=2)
            ui.pagination((333,229,262,21),self,len(runes),2,'@rune_list_page',
                          lambda delta:self.handle(('@rune_list_page',delta),player),
                          attribute='rune_page',wheel_rect=(322,113,284,177))
            ui.button((333,256,262,25),'Appliquer la rune',('@rune_apply',),enabled=bool(item and runes and not domain.bonuses(item)))
        ui.text(self.message or 'Un enchantement par objet.',144,304,GOLD,10,355)
        ui.button((508,297,98,23),'Retour','@workshop')
