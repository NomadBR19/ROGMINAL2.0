"""Narrative decision cards. Commands are internal values, never text inputs."""
import re
from .widgets import GOLD, TEXT, MUTED, GREEN, RARITY, clean


def dialog_content(request, presentation):
    panels = presentation.panels
    panel = panels[-1] if panels else {'title': 'ROGMINAL', 'lines': []}
    if request.kind == 'open_casino' and request.site == 2851 and panels:
        panel = panels[0]
    title = panel['title']
    lines = [clean(line) for line in panel['lines']]
    options = []
    narrative = []
    if request.mode == 'ack':
        return title, lines, [('Continuer', '')]
    if '(o/n)' in request.prompt or any('(o/n)' in line for line in lines):
        narrative = [line for line in lines if '(o/n)' not in line]
        if request.prompt.strip() not in ('>', ''):
            narrative.append(request.prompt.replace('(o/n)', '').strip())
        return title, narrative, [('Confirmer', 'o'), ('Annuler', 'n')]
    for line in lines:
        match = re.match(r'^\s*(\d+|[oqn])\)\s*(.+)', line)
        if match:
            value, label = match.groups()
            if value not in [v for _,v in options]:
                options.append((label, value))
        elif line and not line.startswith(('Commandes', 'Tapez', ' q ', ' - ')):
            narrative.append(line)
    if not options:
        # All remaining non-list decisions in the original rules are yes/no.
        if request.kind == 'game_loop':
            narrative.append(request.prompt.replace('(o/n)', ''))
            options = [('Accepter', 'o'), ('Refuser', 'n')]
        else:
            options = [('Retour', 'q')]
    return title, narrative, options


class Dialogs:
    def __init__(self):
        self.page = 0
        self.scroll = 0
        self.identity = None
        self.options = []

    def draw(self, ui, request, presentation):
        # A dialogue owns input even when drawn over a HUD or another scene.
        ui.buttons = []
        ui.clear_pagination()
        ui.hover_tip = ''
        identity = (request.kind, request.site, id(request))
        if identity != self.identity:
            self.page = self.scroll = 0
            self.identity = identity
            ui.focus = 0
        title, lines, self.options = dialog_content(request,presentation)
        if request.mode=='ack':
            item=request.context.get('item') or request.context.get('it')
            self.event_card(ui,title,lines,RARITY.get(getattr(item,'rarity',None),TEXT),item=item,
                            badge='guardian_relic' if (request.kind,request.site)==('open_village_contract_npc',5863) else None)
            return
        ui.panel((24,47,592,270), border=GOLD)
        ui.text(title.upper(),40,60,GOLD,17,555)
        sprite = {
            'open_shop': 'merchant', 'open_village_shop': 'merchant',
            'open_casino': 'casino', 'open_village_casino_broker': 'casino',
            'open_sage_spell_offer': 'sage', 'open_altar': 'altar',
            'open_enchanter': 'enchanter',
            'enchant_equipment': 'enchanter',
            'open_village_healer': 'healer', 'open_village_contract_npc': 'contract',
            'open_lore_mentor': 'lore', 'open_village_tutorial': 'guide',
            'open_class_trainer': 'trainer', 'open_recycling_workshop': 'trainer',
        }.get(request.kind, request.context.get('npc', {}).get('role', 'npc'))
        ui.panel((40,94,76,95))
        ui.actor(sprite,(78,136),6)
        ui.text('LE SEUIL',49,170,MUTED,9)
        text='\n'.join(lines)
        # Narration has its own scroll; choices remain pinned and reachable.
        words=[]
        for line in text.split('\n'):
            current=''
            for word in line.split():
                if ui.assets.font(12).size(current+' '+word)[0]>462:
                    words.append(current); current=word
                else:
                    current=(current+' '+word).strip()
            words.append(current)
        max_scroll=max(0,(len(words)-1)//7)
        self.scroll=min(max_scroll,max(0,self.scroll))
        for i,line in enumerate(words[self.scroll*7:self.scroll*7+7]):
            ui.text(line,130,94+i*15,TEXT,12,460)
        page_size=4
        self.page=min(self.page,max(0,(len(self.options)-1)//page_size))
        for i,(label,value) in enumerate(self.options[self.page*page_size:(self.page+1)*page_size]):
            ui.button((40+(i%2)*280,231+(i//2)*33,270,28),label,value,tip=label)
        if len(self.options)>page_size:
            ui.pagination((318,294,274,21),self,len(self.options),page_size,'@dialog_page',
                          lambda delta:self.handle(('@dialog_page',delta)),
                          wheel_rect=(24,225,592,92))
        if max_scroll:
            ui.pagination((40,294,274,21),self,len(words),7,'@dialog_scroll',
                          lambda delta:self.handle(('@dialog_scroll',delta)),attribute='scroll',
                          wheel_rect=(40,94,552,125))
        ui.text('Souris / Tab : choisir  ·  Entrée : valider  ·  Échap : retour',40,320,MUTED,10)

    def event_card(self,ui,title,lines,color=TEXT,item=None,badge=None):
        """Brief events keep exploration visible; no unrelated NPC portrait."""
        words=[]
        for paragraph in lines:
            row=''
            for word in paragraph.split():
                candidate=(row+' '+word).strip()
                if ui.assets.font(11).size(candidate)[0]>452 and row:
                    words.append(row); row=word
                else: row=candidate
            if row: words.append(row)
        self.scroll=min(max(0,(len(words)-1)//3),max(0,self.scroll))
        height=42+min(3,len(words))*14+(26 if len(words)>3 else 0)
        top=330-height
        ui.translucent_panel((76,top,488,height))
        ui.text(title,88,top+8,GOLD,12,350 if badge else 355)
        if badge:
            ui.actor(badge,(447,top+15),2)
        for i,line in enumerate(words[self.scroll*3:self.scroll*3+3]):
            ui.text(line,88,top+29+i*14,color,11,450)
        ui.enchantment_frame(item, (84,top+25,472,height-29))
        ui.button((465,top+5,89,21),'Continuer','',skin=False)
        if len(words)>3:
            ui.pagination((88,top+height-25,452,21),self,len(words),3,'@dialog_scroll',
                          lambda delta:self.handle(('@dialog_scroll',delta)),attribute='scroll')

    def handle(self,value):
        if isinstance(value,tuple) and value[0]=='@dialog_scroll':
            self.scroll+=value[1]; return True
        if isinstance(value,tuple) and value[0]=='@dialog_page':
            self.page=max(0,self.page+value[1]); return True
        return False
