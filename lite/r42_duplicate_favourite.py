#!/usr/bin/env python3
"""Pure r42: the duplicate-in-library notice and sheet on the details page.

Upstream 2.8.4 tells you when the work you just opened already looks like something in the library:
a "Possible match in favourites" notice on the details page that opens the other copy, and, when
you favourite, a sheet listing that copy with "Switch to this source" / "Cancel" / "Favourite
anyway". Both live in migration/ui/duplicate, which this build deletes together with the migration
screens, and the details screen's calls into them were cut with it. Put the two files back and the
calls with them - without the "Don't ask again" link, so the check always runs and the sheet always
asks.
"""
import os
import subprocess
import sys

APP = 'app/src/main/kotlin/org/skepsun/kototoro'
DETAILS = APP + '/details/ui/compose/DetailsScreen.kt'
SCROLLABLE = APP + '/details/ui/compose/DetailsScreenScrollable.kt'
USE_CASE = APP + '/migration/domain/FindLibraryDuplicatesUseCase.kt'
SHEET = APP + '/migration/ui/duplicate/DuplicateFavouriteSheet.kt'
VIEW_MODEL = APP + '/migration/ui/duplicate/DuplicateFavouriteViewModel.kt'
COVER = APP + '/migration/ui/MigrationCover.kt'

RESTORE = (SHEET, VIEW_MODEL, COVER)

FAILED = []


def note(message):
    print('r42: ' + message)
    FAILED.append(message)


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def replace(path, old, new, what):
    if not os.path.exists(path):
        note('no such file for %s: %s' % (what, path))
        return
    text = read(path)
    if old not in text:
        note('anchor missing for %s in %s' % (what, os.path.basename(path)))
        return
    write(path, text.replace(old, new, 1))
    print('r42: %s' % what)


def restore_files():
    sha_file = '/tmp/upstream_sha'
    if not os.path.exists(sha_file):
        note('no upstream sha recorded')
        return
    sha = read(sha_file).strip()
    for path in RESTORE:
        result = subprocess.run(['git', 'checkout', sha, '--', path], capture_output=True, text=True)
        if result.returncode == 0 and os.path.exists(path):
            print('r42: restored %s' % path)
        else:
            note('could not restore %s: %s' % (path, result.stderr.strip()[:160]))


STATE = """    val duplicateViewModel: org.skepsun.kototoro.migration.ui.duplicate.DuplicateFavouriteViewModel = hiltViewModel()
    val duplicateResult by duplicateViewModel.duplicates.collectAsStateWithLifecycle()
    var skipDuplicateSheet by remember { mutableStateOf(false) }
"""

PREVIEW = """
    LaunchedEffect(lifecycleOwner, previewContent?.id, previewContent?.source?.name,
        previewContent?.title, previewContent?.altTitles) {
        val current = previewContent ?: return@LaunchedEffect
        lifecycleOwner.lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
            savedElsewhere = duplicateViewModel.preview(current)
        }
    }
"""

DIRECT = """            if (pendingDuplicateCheck && content != null) {
                pendingDuplicateCheck = false
                if (saveToDefaultCategory) {
                    favouriteScope.launch {
                        if (!viewModel.saveToDefaultFavouriteCategory()) {
                            detailsScreenState.setShowFavoriteDialog(true)
                        }
                    }
                } else {
                    detailsScreenState.setShowFavoriteDialog(true)
                }
            }
"""

ASKING = """            val pendingDuplicateResult = if (pendingDuplicateCheck && content != null) duplicateResult else null
            LaunchedEffect(
                pendingDuplicateCheck,
                content?.id,
                pendingDuplicateResult,
                skipDuplicateSheet,
                saveToDefaultCategory,
            ) {
                if (
                    pendingDuplicateCheck &&
                    content != null &&
                    pendingDuplicateResult != null &&
                    (pendingDuplicateResult.isEmpty() || skipDuplicateSheet)
                ) {
                    pendingDuplicateCheck = false
                    if (saveToDefaultCategory) {
                        favouriteScope.launch {
                            if (!viewModel.saveToDefaultFavouriteCategory()) {
                                detailsScreenState.setShowFavoriteDialog(true)
                            }
                        }
                    } else {
                        detailsScreenState.setShowFavoriteDialog(true)
                    }
                }
            }
            if (
                pendingDuplicateCheck &&
                content != null &&
                pendingDuplicateResult != null &&
                pendingDuplicateResult.isNotEmpty() &&
                !skipDuplicateSheet
            ) {
                org.skepsun.kototoro.migration.ui.duplicate.DuplicateFavouriteSheet(
                    content = content,
                    duplicates = pendingDuplicateResult,
                    viewModel = duplicateViewModel,
                    onOpen = { id ->
                        pendingDuplicateCheck = false
                        appRouter.openDetails(id)
                    },
                    onAddAnyway = { skipDuplicateSheet = true },
                    onDismiss = { pendingDuplicateCheck = false },
                )
            }
"""

READING_LABEL_CALL = 'org.skepsun.kototoro.migration.ui.duplicates.readingLabel(row),'
READING_LABEL_LOCAL = '@Composable\nprivate fun duplicateReadingLabel(row: org.skepsun.kototoro.migration.data.LibraryRow): String {\n    val chapter = row.historyChapterNumber\n    val percent = row.historyPercent ?: 0f\n    return when {\n        chapter != null -> stringResource(\n            R.string.duplicate_read_to,\n            if (chapter % 1f == 0f) chapter.toInt().toString() else chapter.toString(),\n        )\n        percent > 0f -> stringResource(R.string.duplicate_read_percent, (percent.coerceIn(0f, 1f) * 100).toInt().coerceAtLeast(1))\n        else -> stringResource(R.string.duplicate_unread)\n    }\n}\n'

DONT_ASK = """            TvTextButton(
                onClick = {
                    viewModel.disableCheck()
                    onAddAnyway()
                },
                modifier = Modifier.align(Alignment.CenterHorizontally),
            ) { Text(stringResource(R.string.duplicate_dont_ask)) }
"""


def main():
    restore_files()

    # --- the details screen asks before favouriting -------------------------
    replace(
        DETAILS,
        "    val snackbarHostState = remember { SnackbarHostState() }\n",
        "    val snackbarHostState = remember { SnackbarHostState() }\n" + STATE,
        'the duplicate check in the details screen',
    )
    replace(
        DETAILS,
        "        if (current != null && favouriteCategories.isEmpty()) {\n"
        "            saveToDefaultCategory = useDefault\n"
        "            pendingDuplicateCheck = true\n",
        "        if (current != null && favouriteCategories.isEmpty()) {\n"
        "            skipDuplicateSheet = false\n"
        "            saveToDefaultCategory = useDefault\n"
        "            pendingDuplicateCheck = true\n"
        "            duplicateViewModel.check(current)\n",
        'the favourite action runs the check',
    )
    replace(
        DETAILS,
        "    var savedElsewhere by remember(previewContent?.id, previewContent?.source?.name) {\n"
        "        mutableStateOf<FavouriteTitle?>(null)\n"
        "    }\n",
        "    var savedElsewhere by remember(previewContent?.id, previewContent?.source?.name) {\n"
        "        mutableStateOf<FavouriteTitle?>(null)\n"
        "    }\n" + PREVIEW,
        'the other-source preview is looked up again',
    )
    replace(DETAILS, DIRECT, ASKING, 'the sheet comes before the favourite')

    # --- the notice names the other copy ------------------------------------
    replace(
        SCROLLABLE,
        "import org.skepsun.kototoro.migration.data.FavouriteTitle\n",
        "import org.skepsun.kototoro.migration.data.FavouriteTitle\n"
        "import org.skepsun.kototoro.migration.ui.duplicate.duplicateSourceTitle\n",
        'the notice imports its title',
    )
    replace(SCROLLABLE, 'text = source.name,', 'text = duplicateSourceTitle(source),',
            'the notice names the other source')

    # --- it always asks -----------------------------------------------------
    replace(SHEET, DONT_ASK, '', 'no "Don\'t ask again" link')
    # The reading label sits in the duplicates screen, which this build does not carry; keep the
    # same label here rather than dropping the line from the card.
    if os.path.exists(SHEET) and READING_LABEL_CALL in read(SHEET):
        write(SHEET, read(SHEET).replace(READING_LABEL_CALL, 'duplicateReadingLabel(row),', 1)
              + '\n' + READING_LABEL_LOCAL)
        print('r42: the reading label moves into the sheet')
    elif os.path.exists(SHEET) and 'duplicateReadingLabel(row),' in read(SHEET):
        print('r42: the reading label is already in the sheet')
    else:
        note('no reading label call to move into the sheet')
    replace(
        VIEW_MODEL,
        "    fun disableCheck() {\n        settings.isDuplicateCheckEnabled = false\n    }\n",
        '', 'no way to switch the check off',
    )
    replace(
        USE_CASE,
        "        if (!settings.isDuplicateCheckEnabled) return null\n",
        '', 'the preview always runs',
    )
    replace(
        USE_CASE,
        "        if (!settings.isDuplicateCheckEnabled) return emptyList()\n",
        '', 'the check always runs',
    )

    if FAILED:
        print('r42 failed: ' + ' | '.join(FAILED))
        return 1
    print('r42: the duplicate notice and sheet are back, and always ask')
    return 0


if __name__ == '__main__':
    sys.exit(main())
