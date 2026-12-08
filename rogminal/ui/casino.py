"""A probability-sized wheel revealing an already committed casino purchase."""
import math
import pygame

from ..core.casino import RARITIES
from ..core.rules import Spell
from .widgets import GOLD, TEXT, MUTED, RARITY
from .management import item_description


JEWELS = {'Commun': (166,185,202), 'Rare': (71,189,252),
          'Épique': (204,106,251), 'Légendaire': (255,200,89)}


def shade(color, amount):
    return tuple(min(255,round(c*amount)) for c in color)


def point(center, angle, radius):
    return (round(center[0]+math.cos(angle)*radius),round(center[1]+math.sin(angle)*radius))


def jewel(surface, center, color, size=5):
    x,y=center
    pygame.draw.polygon(surface,(13,17,27),((x,y-size-2),(x+size+2,y),(x,y+size+2),(x-size-2,y)))
    pygame.draw.polygon(surface,shade(color,.6),((x,y-size),(x+size,y),(x,y+size),(x-size,y)))
    pygame.draw.polygon(surface,color,((x,y-size),(x,y+1),(x-size,y)))
    pygame.draw.line(surface,shade(color,1.4),(x,y-size),(x+size,y))
    pygame.draw.line(surface,shade(color,.85),(x,y+1),(x,y+size))


class CasinoUI:
    DURATION = 2.9

    def __init__(self):
        self.request = None
        self.age = 0.0
        self._last_angle = self._start_angle = self._finish_angle = 0.0
        self._discs = {}

    @staticmethod
    def accepts(request):
        return bool(request and request.kind == 'open_casino' and 'odds' in request.context
                    and (request.context.get('stage') == 'menu' or request.context.get('item') is not None))

    def sync(self, request):
        if request is not self.request:
            self.request = request
            self.age = 0
            self._start_angle = self._last_angle
            if self.accepts(request) and request.context.get('item') is not None:
                rarity = request.context['item'].rarity
                _,start,end = next(s for s in self.sectors(request.context['odds']) if s[0]==rarity)
                finish = -math.pi/2-(start+end)/2
                turns = math.ceil((self._start_angle+math.tau*4-finish)/math.tau)
                self._finish_angle = finish+turns*math.tau

    def blocking(self, request):
        self.sync(request)
        return self.accepts(request) and request.context.get('item') is not None and self.age < self.DURATION

    @staticmethod
    def sectors(odds):
        start = 0
        result = []
        for rarity, weight in zip(RARITIES, odds):
            end = start+math.tau*weight/sum(odds)
            if weight > 0:
                result.append((rarity, start, end))
            start = end
        return result

    def rotation(self, request):
        item = request.context.get('item')
        if item is None:
            return self._start_angle+self.age*.12
        t = min(1, self.age/self.DURATION)
        # Smooth acceleration, then a long deceleration; zero speed at both ends.
        progress = 1-(1-t)**4*(1+4*t)
        return self._start_angle+(self._finish_angle-self._start_angle)*progress

    def disc(self, odds):
        """Cache the engraved face; rotate it with nearest-neighbour sampling."""
        key=tuple(odds)
        if key in self._discs:
            return self._discs[key]
        face=pygame.Surface((182,182),pygame.SRCALPHA)
        center=(91,91)
        pygame.draw.circle(face,(9,13,23),center,90)
        for rarity,start,end in self.sectors(odds):
            color=JEWELS[rarity]
            facets=max(1,math.ceil((end-start)/.48))
            for facet in range(facets):
                a=start+(end-start)*facet/facets
                b=start+(end-start)*(facet+1)/facets
                angles=[a+(b-a)*i/16 for i in range(17)]
                for inner,outer,tint in ((26,83,.24 if facet%2 else .30),(83,88,.75),(79,81,.47)):
                    points=[point(center,v,outer) for v in angles]+[point(center,v,inner) for v in reversed(angles)]
                    pygame.draw.polygon(face,shade(color,tint),points)
                pygame.draw.line(face,(13,16,26),point(center,a,28),point(center,a,88),2)
                if b-a>.16:
                    mid=(a+b)/2
                    jewel(face,point(center,mid,64),color,4)
                    pygame.draw.line(face,shade(color,.6),point(center,mid,38),point(center,mid,47))
                    for offset in (-.07,.07):
                        pygame.draw.line(face,shade(color,.45),point(center,mid+offset,49),point(center,mid,53))
            # Even a tiny epic chance retains a visible coloured edge.
            pygame.draw.line(face,shade(color,1.1),point(center,end,28),point(center,end,88))
        self._discs[key]=face
        if len(self._discs)>12:
            self._discs={key:face}
        return face

    def wheel(self,ui,request,spinning):
        surface=ui.surface
        center=(165,209)
        item=request.context.get('item')
        won=item is not None and not spinning
        color=JEWELS[item.rarity] if won else (100,213,209)
        # Fixed bronze housing, with a stepped highlight and dark inner lip.
        pygame.draw.circle(surface,(6,8,15),(168,215),107)
        for radius,tint in ((105,(44,28,35)),(103,(139,79,48)),(101,(226,167,82)),
                            (98,(78,47,42)),(96,(165,107,57)),(94,(236,190,103)),(92,(16,20,31))):
            pygame.draw.circle(surface,tint,center,radius)
        angle=self.rotation(request)
        self._last_angle=angle%math.tau
        face=pygame.transform.rotate(self.disc(request.context['odds']),-math.degrees(angle%math.tau))
        surface.blit(face,face.get_rect(center=center))
        # The lamps chase around the fixed rim and settle into the winning colour.
        for i in range(32):
            phase=i*math.tau/32
            lit=won or (i-int(self.age*(22 if spinning else 5)))%8<2
            x,y=point(center,phase,99)
            pygame.draw.rect(surface,(49,31,31),(x-2,y-2,5,5))
            pygame.draw.rect(surface,shade(color,.8) if won else (255,222,141) if lit else (134,91,55),
                             (x-1,y-1,3,3))
            if lit: surface.set_at((x,y),shade(color,1.4) if won else (255,249,206))
        # A faceted stone sits in the stationary centre, replacing the flat letter.
        for radius,tint in ((28,(13,16,25)),(25,(165,105,57)),(23,(245,200,120)),
                            (21,(54,38,42)),(18,(20,28,39))):
            pygame.draw.circle(surface,tint,center,radius)
        jewel(surface,center,color,13)
        for i in range(4):
            jewel(surface,point(center,i*math.pi/2,24),(241,199,117),2)
        # Hinged pointer flicks during the spin, then rests precisely at twelve.
        tilt=round(math.sin(self.age*55)*3*(1-min(1,self.age/self.DURATION))) if spinning else 0
        pygame.draw.polygon(surface,(52,29,32),((155,96),(177,96),(167+tilt,128)))
        pygame.draw.polygon(surface,(234,172,80),((155,94),(175,94),(165+tilt,123)))
        pygame.draw.polygon(surface,(255,237,166),((157,95),(165,97),(165+tilt,119)))
        jewel(surface,(165,96),(255,212,126),5)
        if won:
            for i in range(8):
                phase=i*2.4+self.age*.2
                x,y=point(center,phase,111)
                if math.sin(self.age*5+i)>0.2:
                    pygame.draw.line(surface,color,(x-2,y),(x+2,y))
                    pygame.draw.line(surface,color,(x,y-2),(x,y+2))

    def draw(self, ui, request, dt, speed=1):
        self.sync(request)
        self.age += max(0, min(.1, dt))*speed
        ui.buttons = []
        ui.hover_tip = ''
        ctx = request.context
        item = ctx.get('item')
        spinning = item is not None and self.age < self.DURATION
        ui.panel((24,42,592,287), border=GOLD)
        ui.text('LA ROUE DES FORTUNES',42,55,GOLD,19)
        ui.text(f'Étage {ctx["depth"]} · {ctx["player"].gold} or',402,60,TEXT,12)
        batch=ctx.get('count',1)>1
        ui.text('10 tirages indépendants · la roue montre le meilleur lot.' if batch
                else 'Un tour : 20 or. Dix tours : 200 or.',42,83,MUTED,11)

        self.wheel(ui,request,spinning)

        if item is None or spinning:
            ui.text('CHANCES DE GAIN',299,111,GOLD,13)
            for i,(rarity,weight) in enumerate(zip(RARITIES,ctx['odds'])):
                y=135+i*23
                pygame.draw.rect(ui.surface,(20,24,34),(295,y,301,21))
                jewel(ui.surface,(307,y+10),JEWELS[rarity],3)
                ui.text(rarity,322,y+5,RARITY[rarity],11)
                ui.text(f'{weight:.2f} %',519,y+5,RARITY[rarity],11)
            ui.text('Revente : 10 or max. Non recyclables.',295,236,MUTED,10)
            if ctx['player'].klass=='Mage':
                ui.text('Mage : 3 % de parchemins par tour.',295,248,GOLD,10)
            if spinning:
                ui.text('Faites vos jeux…' if self.age<.8 else 'La roue ralentit…',311,293,GOLD,14)
            else:
                ui.button((295,259,145,26),'1 tour · 20 or','1',enabled=ctx['player'].gold>=20,accent=GOLD)
                ui.button((449,259,148,26),'10 tours · 200 or','10',enabled=ctx['player'].gold>=200,accent=GOLD)
                ui.button((295,292,302,24),'Retour','q')
        elif batch:
            ui.text('VOS 10 GAINS',295,111,GOLD,14)
            for index,prize in enumerate(ctx['items']):
                x=295+(index%2)*153
                y=137+(index//2)*28
                color=JEWELS[prize.rarity]
                pygame.draw.rect(ui.surface,(20,24,34),(x,y,148,26))
                ui.surface.blit(ui.assets.item(prize,2,phase=ui.elapsed),(x+3,y+5))
                ui.text(prize.name,x+24,y+3,color,10,120)
                ui.text(prize.rarity,x+24,y+15,MUTED,8,120)
                if pygame.Rect(x,y,148,26).collidepoint(ui.mouse):
                    ui.hover_tip=prize.name+'\n'+item_description(prize,ctx['player'])
                    ui.hover_owner=('casino_prize',index)
            ui.button((295,286,302,28),'10 gains reçus · Continuer','',accent=JEWELS[item.rarity])
        else:
            color = JEWELS[item.rarity]
            ui.text('VOUS REMPORTEZ',295,111,GOLD,14)
            for radius,amount in ((32,.10),(27,.15),(22,.22)):
                pygame.draw.circle(ui.surface,shade(color,amount),(435,162),radius)
            if isinstance(item,Spell):
                ui.animated_scroll(item.rarity,(435,162),6)
            else:
                ui.animated_item(item,(435,162),6)
            ui.wrap(item.name,295,194,295,color,14,max_lines=2)
            ui.text(item.rarity.upper(),295,230,color,12)
            ui.text('Parchemin reçu dans le grimoire.' if isinstance(item,Spell) else 'Ajouté à votre inventaire.',295,250,TEXT,11)
            ui.enchantment_frame(item,(291,188,307,57))
            ui.button((295,286,302,28),'Continuer','',tip=item_description(item,ctx['player']),accent=color)
            # Brief golden/rareness confetti, entirely analytical and RNG-free.
            age = self.age-self.DURATION
            if age < .8:
                for i in range(26):
                    phase = i*2.4
                    distance = 22+age*(35+i%5*12)
                    x = round(435+math.cos(phase)*distance)
                    y = round(161+math.sin(phase)*distance+age*age*24)
                    pygame.draw.rect(ui.surface,color,(x,y,2,2))
