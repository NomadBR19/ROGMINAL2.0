"""Equipment cards, precise +1 previews and native-sprite result animations."""
import math
import pygame
from ..core import rules
from .management import rarity_label, item_description, item_effects
from .widgets import GOLD, TEXT, MUTED, GREEN, RED, BLUE, RARITY


class UpgradeUI:
    DURATION = 1.25

    def __init__(self):
        self.request=None
        self.started=0

    def sync(self,request,elapsed):
        if self.request is not request:
            self.request=request; self.started=elapsed

    def blocking(self,request,elapsed):
        self.sync(request,elapsed)
        return bool(request and request.kind=='enchant_equipment'
                    and request.context.get('stage')=='result'
                    and request.context.get('result',{}).get('status') in ('upgraded','broke','guarded')
                    and elapsed-self.started < self.DURATION)

    def card(self,ui,item,rect,preview=True,player=None,depth=None):
        rect=pygame.Rect(rect); x,y,w,h=rect
        color=RARITY.get(item.rarity,TEXT)
        ui.panel(rect,border=color)
        ui.animated_item(item,(x+24,y+27),4)
        ui.wrap(item.name,x+48,y+13,w-58,color,11,max_lines=2)
        ui.enchantment_frame(item,(x+44,y+9,w-49,32))
        ui.text(rarity_label(item),x+9,y+51,color,10,w-18)
        after=rules.upgrade_item(item) if preview and rules._can_upgrade_item(item,player,depth) else None
        ui.text('ACTUEL → +1' if after else rules._item_upgrade_cap_text(item,player,depth),x+9,y+69,GOLD,10,w-18)
        for i,(name,key) in enumerate((('PV','hp_bonus'),('ATK','atk_bonus'),('DEF','def_bonus'),('CRIT','crit_bonus'),('POUV','pouv'))):
            value=(item.special or {}).get(key,0) if key=='pouv' else getattr(item,key)
            future=(after.special or {}).get(key,0) if key=='pouv' and after else getattr(after,key,0) if after else value
            fmt=lambda v:f'{v*100:+.0f}%' if key=='crit_bonus' else f'{v:+g}'
            ui.text(name,x+9,y+86+i*14,MUTED,11)
            ui.text(fmt(value)+(f' → {fmt(future)}' if after else ''),x+55,y+86+i*14,GREEN if after and future>value else TEXT,11,w-65)
        effect=item_effects(item)
        ui.wrap(effect,x+9,y+158,w-18,color,10,max_lines=2)
        if rect.collidepoint(ui.mouse):
            ui.hover_tip=item_description(item,None,compare=False)

    def draw(self,ui,request,presentation):
        self.sync(request,ui.elapsed)
        ctx=request.context; p=ctx['player']; stage=ctx.get('stage'); depth=ctx.get('depth')
        ui.buttons=[]
        ui.panel((8,43,624,294),border=BLUE)
        ui.text('RENFORCEMENT',24,55,BLUE,20)
        if stage=='item':
            ui.text(f"Coût : {ctx['upgrade_cost']} or · Votre or : {p.gold}",24,84,GOLD,11)
            entries=ctx['equipped']; width=596//max(1,len(entries))
            for i,(_,item) in enumerate(entries):
                x=22+i*width
                self.card(ui,item,(x,105,width-6,190),player=p,depth=depth)
                can=rules._can_upgrade_item(item,p,depth)
                risk=rules._upgrade_break_chance_for_item(item,ctx['break_chance'])
                ui.button((x,301,width-6,25),f'Choisir · casse {risk:.0%}' if can else 'Limite atteinte',str(i+1),enabled=can and p.gold>=ctx['upgrade_cost'])
            if not entries: ui.text('Équipez un objet pour le renforcer.',37,151,MUTED,14)
            ui.button((509,53,107,25),'Retour','q')
        elif stage in ('confirm','guard'):
            item=ctx.get('item') or p.equipment.get(ctx.get('slot'))
            if item: self.card(ui,item,(175,101,290,194),player=p,depth=depth)
            text=(f"Coût {ctx['upgrade_cost']} or · Risque de casse {ctx['break_chance']:.1%}"
                  if stage=='confirm' else 'Utiliser un fragment pour protéger cet objet maudit ?')
            ui.text(text,24,83,GOLD,12,588)
            ui.button((175,302,139,25),'Renforcer' if stage=='confirm' else 'Protéger','o')
            ui.button((326,302,139,25),'Annuler' if stage=='confirm' else 'Sans protection','n')
        else:
            result=ctx.get('result',{}); status=result.get('status')
            item=result.get('new') or result.get('item')
            age=max(0,ui.elapsed-self.started)
            if status=='broke' and item:
                ui.text('OBJET BRISÉ',245,90,RED,20)
                ui.text(item.name,144,119,TEXT,13,370)
                self.shatter(ui,item,age)
                ui.text('L’équipement est perdu.',210,263,MUTED,12)
            elif item and status in ('upgraded','guarded'):
                old=result.get('old') or item
                self.card(ui,item if age>=self.DURATION else old,(263,99,348,195),preview=False)
                self.evolve(ui,old,item,age,guarded=status=='guarded')
                ui.text('Objet renforcé.' if status=='upgraded' else 'Échec : le fragment a protégé l’objet.',24,80,GREEN,12,580)
                label=(f'+{rules._item_upgrade_level(old)} → +{rules._item_upgrade_level(item)}'
                       if status=='upgraded' else 'OBJET PRÉSERVÉ')
                ui.text(label,63,269,GOLD if status=='upgraded' else BLUE,13,182)
            else:
                ui.wrap('Renforcement impossible : objet absent, limite atteinte ou or insuffisant.',40,125,555,RED,13,max_lines=4)
            ui.text(f'Or restant : {p.gold}',24,309,GOLD,11)
            ui.button((463,302,150,25),'Continuer','',enabled=not self.blocking(request,ui.elapsed))

    @staticmethod
    def evolve(ui,old,new,age,guarded=False):
        """Charge, flash, then reveal a strengthened sprite; never alter assets/RNG."""
        progress=min(1,max(0,age/UpgradeUI.DURATION))
        center=(144,187)
        color=BLUE if guarded else RARITY.get(new.rarity,GOLD)
        active=math.sin(math.pi*progress)
        radius=round(46+18*active)
        pygame.draw.circle(ui.surface,color,center,radius,2)
        for i in range(12):
            angle=i*math.tau/12+progress*math.pi
            distance=radius+9+12*active
            x=round(center[0]+math.cos(angle)*distance)
            y=round(center[1]+math.sin(angle)*distance)
            pygame.draw.line(ui.surface,color,(x-3,y),(x+3,y),2)
            pygame.draw.line(ui.surface,color,(x,y-3),(x,y+3),2)
        source=ui.assets.item(new if progress>=.6 else old,8,phase=ui.elapsed)
        size=round(64*(1+.18*active))
        sprite=pygame.transform.scale(source,(size,size))
        flash=max(0,1-abs(progress-.6)/.14)
        if flash:
            sprite=sprite.copy()
            sprite.fill((round(220*flash),)*3+(0,),special_flags=pygame.BLEND_RGBA_ADD)
        ui.surface.blit(sprite,sprite.get_rect(center=center))
        if guarded:
            pygame.draw.polygon(ui.surface,BLUE,((106,144),(182,144),(180,207),(144,240),(108,207)),3)

    @staticmethod
    def shatter(ui,item,age):
        source=ui.assets.item(item,8,phase=ui.elapsed)
        progress=min(1,max(0,(age-.3)/.85))
        if age<.3:
            # Visible tremor and cracks precede the breakup.
            shake=round(3*math.sin(age*95))
            ui.surface.blit(source,(288+shake,155))
            if age>.08:
                pygame.draw.lines(ui.surface,RED,False,((314+shake,158),(327+shake,179),(311+shake,196),(330+shake,216)),2)
            return
        for row in range(4):
            for col in range(4):
                piece=source.subsurface((col*16,row*16,16,16)).copy()
                piece=pygame.transform.rotate(piece,(col-1.5)*45*progress)
                piece.set_alpha(round(255*(1-progress)))
                x=288+col*16+(col-1.5)*38*progress
                y=155+row*16+(row-1.5)*22*progress+55*progress*progress
                ui.surface.blit(piece,(round(x),round(y)))
