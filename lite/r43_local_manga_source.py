#!/usr/bin/env python3
"""Pure r43: the local manga source opens the local library (upstream 2.8.5, #1358).

2.8.5 puts the built-in local manga source into Explore's source shortcuts. Its Explore screen is
upstream's in this build, so the shortcut arrives by itself - but the screen it navigates to is
handled in MainShellScene, which this build takes from the manga-only fork, so tapping the shortcut
landed on the remote-list path for a source that has no remote parser. Give the content-list route
the local branch upstream added: the local list view model, its filters, and the same list route.
"""
import os
import sys

APP = 'app/src/main/kotlin/org/skepsun/kototoro'
SHELL = APP + '/main/ui/compose/MainShellScene.kt'

ANCHOR = (
    "            val pendingFilter = remember(key.sourceName) { PendingContentListNavigation.consumeFilter() }\n"
    "            val pendingSortOrder = remember(key.sourceName) { PendingContentListNavigation.consumeSortOrder() }\n"
)

BRANCH = """
            // 2.8.5: the built-in local manga source has no remote parser; its list is the local one.
            if (key.sourceName == org.skepsun.kototoro.core.model.LocalMangaSource.name) {
                RouteLiquidGlassBackdrop(ownerKey = "content_list:${key.sourceName}", active = true) {
                    val localViewModel = hiltViewModel<org.skepsun.kototoro.local.ui.LocalListViewModel>(
                        key = "content_list:${key.sourceName}:local",
                    )
                    LaunchedEffect(localViewModel, pendingFilter, pendingSortOrder) {
                        pendingSortOrder?.let(localViewModel.filterCoordinator::setSortOrder)
                        pendingFilter?.let(localViewModel.filterCoordinator::setAdjusted)
                    }
                    CompositionLocalProvider(LocalNavAnimatedVisibilityScope provides animatedVisibilityScope) {
                        AppSearchContentListRoute(
                            appRouter = appRouter,
                            onBackClick = { mainNavState.pop() },
                            onOpenDetails = { content, sharedElementKey ->
                                navigateToDetailsWithContent(content, sharedElementKey)
                            },
                            viewModel = localViewModel,
                        )
                    }
                }
                return
            }
"""

FAILED = []


def note(message):
    print('r43: ' + message)
    FAILED.append(message)


def main():
    if not os.path.exists(SHELL):
        note('no ' + SHELL)
        return 1
    text = open(SHELL, encoding='utf-8').read()
    if 'LocalMangaSource.name' in text:
        print('r43: the local manga source already has its branch')
        return 0
    if ANCHOR not in text:
        note('no anchor for the content list route in MainShellScene.kt')
        return 1
    for symbol in ('hiltViewModel<', 'RouteLiquidGlassBackdrop(', 'AppSearchContentListRoute(',
                   'LocalNavAnimatedVisibilityScope', 'navigateToDetailsWithContent', 'mainNavState'):
        if symbol not in text:
            note('MainShellScene.kt has no %s to build the branch with' % symbol)
    if FAILED:
        return 1
    open(SHELL, 'w', encoding='utf-8').write(text.replace(ANCHOR, ANCHOR + BRANCH, 1))
    print('r43: the local manga source opens the local library')
    return 0


if __name__ == '__main__':
    sys.exit(main())
