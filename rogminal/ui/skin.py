"""Native Dungeon UI borders: tile the rails, preserve the ornaments."""
import pygame


# Atlas rectangle and left/top/right/bottom insets. The small square has plain
# rails; its corners can frame a large window without stretching a centre jewel.
FRAMES = {
    'window': ((24, 72, 24, 24), (7, 7, 7, 7)),
    'tabs': ((24, 72, 24, 24), (7, 7, 7, 7)),
    'slot': ((24, 72, 24, 24), (7, 7, 7, 7)),
    'panel': ((64, 40, 40, 24), (6, 7, 6, 6)),
    'button': ((24, 120, 23, 9), (4, 3, 4, 3)),
}
GEM_COLORS = ((218, 109, 119), (127, 192, 152), (225, 184, 101), (120, 175, 220))


class DungeonSkin:
    def __init__(self, root):
        try:
            self.atlas = pygame.image.load(str(root / 'dungeonui.v1.png'))
            self.atlas.set_colorkey((0, 0, 0))
        except (pygame.error, OSError):
            self.atlas = None

    def action_face(self, size, active=False, enabled=True):
        """Compact charcoal/bronze face matching the other interface buttons."""
        width, height = size
        result = pygame.Surface(size, pygame.SRCALPHA)
        active = active and enabled
        base = (49, 34, 32) if active else (29, 25, 30)

        def tint(amount):
            return tuple(max(0, min(255, c+amount)) for c in base)

        # Keep the cast shadow within the hit rectangle, below the raised face.
        body_height = height-1
        pygame.draw.rect(result, (6, 7, 13), (2, 3, width-4, height-3))
        for y in range(2, body_height-2):
            # Discrete bands rather than a smooth, non-pixel-art gradient.
            band = round((6-10*(y-2)/max(1, body_height-5))/2)*2
            pygame.draw.line(result, tint(band), (2, y), (width-3, y))
        pygame.draw.line(result, tint(16), (5, 3), (width-6, 3))
        pygame.draw.line(result, tint(-10), (5, body_height-4), (width-6, body_height-4))

        # Use the small button rails, not the heavy square-window ornaments.
        rim = self.frame((width, body_height), 'button')
        rim.set_alpha(245 if active else 175)
        result.blit(rim, (0, 0))
        if not enabled:
            result.fill((100, 100, 100, 255), special_flags=pygame.BLEND_RGBA_MULT)
        return result

    @staticmethod
    def _tile(target, source, rect):
        """Repeat at native resolution, cropping only the last repetition."""
        for y in range(rect.top, rect.bottom, source.get_height()):
            for x in range(rect.left, rect.right, source.get_width()):
                area = (0, 0, min(source.get_width(), rect.right-x),
                        min(source.get_height(), rect.bottom-y))
                target.blit(source, (x, y), area)

    def frame(self, size, style, accent=None):
        result = pygame.Surface(size, pygame.SRCALPHA)
        if self.atlas is None:
            pygame.draw.rect(result, (104, 73, 55), result.get_rect(), 1)
            return result
        crop, (left, top, right, bottom) = FRAMES[style]
        source = self.atlas.subsurface(crop)
        width, height = size
        if width < left+right or height < top+bottom:
            return self.frame(size, 'button', accent) if style != 'button' else result
        sx = (0, left, crop[2]-right, crop[2])
        sy = (0, top, crop[3]-bottom, crop[3])
        dx = (0, left, width-right, width)
        dy = (0, top, height-bottom, height)
        for row in range(3):
            for column in range(3):
                if row == column == 1:
                    continue
                piece = source.subsurface((sx[column], sy[row],
                                            sx[column+1]-sx[column], sy[row+1]-sy[row]))
                dest = pygame.Rect(dx[column], dy[row], dx[column+1]-dx[column], dy[row+1]-dy[row])
                self._tile(result, piece, dest)
        if style == 'window' and width >= 80:
            index = (min(range(4), key=lambda i: sum((a-b)**2 for a, b in zip(accent, GEM_COLORS[i])))
                     if accent is not None else 0)
            result.blit(self.atlas, ((width-8)//2, 0), (16+index*8, 24, 8, 8))
        elif style == 'tabs' and width >= 80:
            for index in range(3):
                result.blit(self.atlas, (10+index*8, 0), (64+index*8, 24, 8, 8))
        return result
