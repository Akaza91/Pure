"""Pure item 4: the selected chapter wears a dark navy frame instead of a pale wash.

Selection used to be a tinted fill (and, on the grid card, a translucent primary overlay on top of
the artwork). It reads as a wash rather than a choice. Both shapes now draw a 2-3 dp navy frame and
nothing else, so the cover underneath stays readable. The frame lightens on a dark surface, where a
near-black line would disappear.
"""
import sys

CARD = 'core-ui/src/commonMain/kotlin/org/skepsun/kototoro/core/ui/chapters/ChapterItemCard.kt'


def die(message):
    print('navy-frame: ' + message)
    sys.exit(1)


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def rep(path, old, new, count=1):
    text = read(path)
    found = text.count(old)
    if found != count:
        die('%s: expected %d occurrence(s) of %r, found %d' % (path, count, old[:80], found))
    write(path, text.replace(old, new))


def need(path, fragment):
    if fragment not in read(path):
        die('%s: missing %r' % (path, fragment))


# --- imports --------------------------------------------------------------
rep(CARD,
    'import androidx.compose.foundation.background\n',
    'import androidx.compose.foundation.background\n'
    'import androidx.compose.foundation.border\n')

rep(CARD,
    'import androidx.compose.ui.graphics.Color\n',
    'import androidx.compose.ui.graphics.Color\n'
    'import androidx.compose.ui.graphics.luminance\n')

# --- the frame colour -----------------------------------------------------
anchor = '/** Resolved presentation only; chapter identity, resources and persistence stay in each host. */'
if anchor not in read(CARD):
    die('card header comment not found')
rep(CARD, anchor,
    '''/**
 * The frame around a selected chapter: near-black navy on a light surface, a lighter navy on a dark
 * one, because a near-black line disappears into the dark surface. Both sit in the same blue family,
 * so the selection reads the same way in either theme.
 */
@Composable
private fun selectionOutline(): Color =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) Color(0xFF8FA9CE) else Color(0xFF0D1B2A)

/** Resolved presentation only; chapter identity, resources and persistence stay in each host. */''')

# --- the list row: a frame, not a wash ------------------------------------
rep(CARD,
    '''                isSelected -> Modifier.background(
                    MaterialTheme.colorScheme.primaryContainer.copy(alpha = .5f), RoundedCornerShape(8.dp))''',
    '''                // Pure: a deliberate dark navy frame. The pale fill it used to be read as a tint.
                isSelected -> Modifier.border(
                    BorderStroke(2.dp, selectionOutline()), RoundedCornerShape(8.dp))''')

# --- the grid card: frame only --------------------------------------------
rep(CARD,
    '''        colors = CardDefaults.cardColors(
            containerColor = when {
                isSelected -> MaterialTheme.colorScheme.primaryContainer.copy(alpha = contentAlpha)
                // Keep dimmed thumbnail cards transparent behind the artwork so alpha-blended covers''',
    '''        colors = CardDefaults.cardColors(
            containerColor = when {
                // Keep dimmed thumbnail cards transparent behind the artwork so alpha-blended covers''')

rep(CARD,
    '''            isSelected -> BorderStroke(4.dp, MaterialTheme.colorScheme.primary.copy(alpha = contentAlpha))''',
    '''            // Pure: selection is a deliberate dark frame, not a fill, so the cover stays readable.
            isSelected -> BorderStroke(3.dp, selectionOutline())''')

rep(CARD,
    '''                if (isSelected) {
                    Box(
                        Modifier.matchParentSize().background(
                            MaterialTheme.colorScheme.primary.copy(alpha = .3f * contentAlpha),
                        ),
                    )
                }
''',
    '')

need(CARD, 'private fun selectionOutline(): Color')
need(CARD, 'isSelected -> Modifier.border(')
need(CARD, 'isSelected -> BorderStroke(3.dp, selectionOutline())')
if 'isSelected -> MaterialTheme.colorScheme.primaryContainer.copy(alpha = contentAlpha)' in read(CARD):
    die('the pale selection fill survived on the grid card')

print('navy-frame: selected chapter framed in navy, fill and overlay gone')
