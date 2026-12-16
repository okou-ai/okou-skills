"""One self-contained art direction per plate, using measured text zones."""
import hashlib

# Surface, type to be added later, image direction, secondary ink pair for the renderer.
PROFILES={
 'swiss-modernism':(
    'warm ivory uncoated paper, high value and quiet', 'near-black',
    'Swiss International Typographic Style, a spare 1960s offset print. Articulate a single enormous vermilion orthogonal step on the right and lower edge. A sharply cut black-and-white documentary photograph of the subject crosses its edge from the lower right at a bold scale. Asymmetric grid. Tactile paper fibres, very fine black offset grain. Only ivory, vermilion and neutral greys. No decorative patterns.',
    ('#fff9e9','#fff9e9')),
 'bauhaus':(
    'pale warm buff paper, bright and uncluttered','black',
    'An original Bauhaus construction on lightly toothy stock, entirely flat cut shapes. Make the subject itself the mechanism. Reduce its distinctive silhouette to arcs, countershapes and hard straight cuts. One black axis on the right, cobalt, vermilion and sunflower yellow in 3 to 6 oversized interlocking forms. Graphic tension with matte pigment and faint dry ink edges. No photographs, 3D shading or pictogram collections.',
    ('#fff6da','#fff6da')),
 'brutalist-design':(
    'pale grey raw concrete in soft even daylight, very light with fine pores','heavy black',
    'Brutalist photographic poster. Exaggerated scale, a tactile concrete wall and a dramatic diagonal rupture in the lower field. Place one stark monochrome photographic silhouette of the subject against a single acid-yellow cut in that rupture, cropped with tension. Black and white photocopier grain, coarse broken toner at the edge and actual concrete pores. A single fluorescent yellow accent is the only colour. Keep any night atmosphere within the lower photograph.',
    ('#fffae9','#fffae9')),
 'risograph':(
    'very pale blush paper with only scattered microscopic flecks, evenly bright','cobalt and dark raspberry',
    'Two-ink Risograph. One very large intimate ultramarine photographic cutout of the subject entering from the bottom right and one saturated fluorescent pink sun behind it. Strong violet where the two inks overlap. Coarse halftone dots visible even at thumbnail size, dry uncoated fibres, slight plate misregistration, tiny paper pinholes in the blue shadows and clumped stipple. Preserve broad ink masses. No digital gradients or third ink.',
    ('#fff1de','#ffe7ef')),
 'art-deco':(
    'deep near-black ink, very dark, unbroken and free of gilding','antique gold',
    'A sumptuous 1930s Art Deco foil print. One sculptural centred interpretation of the subject in the lower two thirds, with elegant geometric repetition derived from its shape. Black lacquer, embossed warm champagne gold, subtly worn metallic ink and hairline detailing. Symmetric stepped corner ornaments close to the outermost side edges. Restrained radial rays start low and stop well before the upper opening. Keep the whole upper centre dark. No crest, monograms, glitter or brass plaque.',
    ('#302016','#302016')),
 'mid-century-modern':(
    'pale cream stock, luminous and even','dark charcoal',
    'A mid-century modern gouache advertising illustration, sophisticated and playful 1950s cut paper. A single tactile vignette anchored in the lower half, with burnt-orange and ochre curves sweeping inward on the right. Muted olive and deep teal in the shadows. A small period starburst can balance the upper right. Subtle brush drag, dry gouache and visible paper tooth. Keep the visual idea simple, with large expressive silhouettes.',
    ('#fff4d9','#fff4d9'))}

def plate(k,subject,layout):
    if not isinstance(subject,str) or not subject.strip():raise ValueError('Supply a subject for the plate.')
    background,ink,style,_=PROFILES[k]
    zones=layout['auto_type']['quiet_zones']
    positions=[]
    for zone in zones:
        l,t,r,b=zone['rect_pct']
        positions.append(f'x {l}–{r}%, y {t}–{b}%')
    prompt=('One text-free finished artwork plate, portrait 3:4, full bleed. Subject: '+subject.strip().rstrip('.')+'. '
            +style+' Keep the subject unmistakable and make it the visual focus. '
            'Leave natural negative space of '+background+' for later '+ink+' typography in these areas measured from top left: '
            +' and '.join(positions)+'. No lettering in the artwork. No focal edges, shadows, bright stripes, frames or rays inside those areas. '
            'Continue the same surface naturally to the edges. Never draw a boundary, a caption panel or a blank rectangle around them. '
            'No words, numbers, symbols resembling letters, brand marks, codes, watermark, UI, mockup or sheet of variants.')
    return dict(style=k,subject=subject,background=background,planned_ink=ink,
                prompt=prompt,sha256=hashlib.sha256(prompt.encode()).hexdigest())

