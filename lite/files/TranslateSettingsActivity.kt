package org.skepsun.kototoro.reader.mangatranslate

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.skepsun.kototoro.R
import org.skepsun.kototoro.core.util.ext.resolveFile
import org.skepsun.kototoro.settings.compose.SettingsActionPreference
import org.skepsun.kototoro.settings.compose.SettingsContentHorizontalPadding
import org.skepsun.kototoro.settings.compose.SettingsChoiceOption
import org.skepsun.kototoro.settings.compose.SettingsChoicePreference
import org.skepsun.kototoro.settings.compose.SettingsInfoPreference
import org.skepsun.kototoro.settings.compose.SettingsPreferenceGroup
import org.skepsun.kototoro.settings.compose.SettingsSectionScaffold
import org.skepsun.kototoro.settings.compose.SettingsSwitchPreference
import org.skepsun.kototoro.settings.compose.SettingsTextInputPreference
import org.skepsun.kototoro.settings.compose.settingsContentTopInset

/**
 * Translation settings as a menu: one row per group on the root screen, each opening its own page.
 * Every row is the app's own settings row, so the screen reads like Appearance.
 */
class TranslateSettingsActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        TranslateSettings.init(this)
        setContent {
            MaterialTheme {
                TranslateSettingsScreen(this)
            }
        }
    }
}

private enum class TranslateSettingsPage(val title: String) {
    ROOT("إعدادات الترجمة"),
    PAGES("ترجمة الصفحات"),
    FONT("خط الترجمة وحجمها"),
    ENGINE("محرك الترجمة ومفتاحه"),
    CHAPTER("ترجمة الفصل كله"),
    STORAGE("مكان ملفات الترجمة"),
    LOG("سجل الترجمة"),
}

@Composable
private fun TranslateSettingsScreen(activity: ComponentActivity) {
    var page by rememberSaveable { mutableStateOf(TranslateSettingsPage.ROOT) }
    var enabled by remember { mutableStateOf(TranslateSettings.isEnabledGlobally(activity)) }
    var auto by remember { mutableStateOf(TranslateSettings.isAuto(activity)) }
    var prefetch by remember { mutableStateOf(TranslateSettings.prefetchCount(activity)) }
    var overlay by remember { mutableStateOf(TranslateSettings.isOverlayBackground(activity)) }
    var fontChoice by remember { mutableStateOf(TranslateSettings.font(activity)) }
    var sizeChoice by remember { mutableStateOf(TranslateSettings.size(activity)) }
    var bold by remember { mutableStateOf(TranslateSettings.isBold(activity)) }
    var sourceLanguage by remember { mutableStateOf(TranslateSettings.sourceLanguage(activity)) }
    var cloudOcr by remember { mutableStateOf(TranslateSettings.isCloudOcr(activity)) }
    var engine by remember { mutableStateOf(TranslateSettings.engine(activity)) }
    var provider by remember { mutableStateOf(TranslateSettings.aiProvider(activity)) }
    var aiKey by remember { mutableStateOf(TranslateSettings.aiKey(activity)) }
    var model by remember { mutableStateOf(TranslateSettings.aiModel(activity)) }
    var endpoint by remember { mutableStateOf(TranslateSettings.aiEndpoint(activity)) }
    var testing by remember { mutableStateOf(false) }
    var testResult by remember { mutableStateOf("") }
    var userFontRevision by remember { mutableStateOf(0) }
    var fontImportStatus by remember { mutableStateOf("") }
    var importingFont by remember { mutableStateOf(false) }
    var showFontLicences by remember { mutableStateOf(false) }
    var cacheSize by remember { mutableStateOf(0L) }
    var pinnedSize by remember { mutableStateOf(0L) }
    var storagePath by remember { mutableStateOf(TranslateSettings.storageRoot(activity).absolutePath) }
    var storageIsDefault by remember { mutableStateOf(TranslateSettings.isDefaultStorage(activity)) }
    var storageBusy by remember { mutableStateOf(false) }
    var storageStatus by remember { mutableStateOf("") }
    var storageNeedsPermission by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val cache = remember { TranslateCache(activity) }
    val hasUserFont = remember(userFontRevision) { TranslateSettings.hasUserFont(activity) }
    val currentManga = remember { TranslateSettings.currentMangaId(activity) }

    val refreshSizes: suspend () -> Unit = {
        cacheSize = withContext(Dispatchers.IO) { cache.sizeBytes() }
        pinnedSize = withContext(Dispatchers.IO) { cache.pinnedBytes() }
    }

    LaunchedEffect(Unit) { refreshSizes() }

    val pickFontFile = androidx.activity.compose.rememberLauncherForActivityResult(
        androidx.activity.result.contract.ActivityResultContracts.OpenDocument(),
    ) { uri ->
        if (uri != null) {
            importingFont = true
            scope.launch {
                val result = withContext(Dispatchers.IO) {
                    runCatching { TranslateSettings.importUserFont(activity, uri) }
                }
                importingFont = false
                if (result.isSuccess) {
                    fontChoice = TranslateSettings.Font.USER
                    userFontRevision++
                    fontImportStatus = "تم تحميل خطك."
                } else {
                    fontImportStatus = "تعذّر تحميل هذا الخط. لم يتغيّر خطك السابق."
                    TranslateStore.record("font import failed, previous font kept")
                }
            }
        }
    }

    val pickStorageFolder = androidx.activity.compose.rememberLauncherForActivityResult(
        androidx.activity.result.contract.ActivityResultContracts.OpenDocumentTree(),
    ) { uri ->
        if (uri != null && !storageBusy) {
            storageBusy = true
            storageStatus = "جاري نقل ملفات الترجمة..."
            scope.launch {
                val result = withContext(Dispatchers.IO) {
                    runCatching {
                        runCatching {
                            activity.contentResolver.takePersistableUriPermission(
                                uri,
                                android.content.Intent.FLAG_GRANT_READ_URI_PERMISSION or
                                    android.content.Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
                            )
                        }
                        val dir = uri.resolveFile(activity) ?: error("not a folder on this phone")
                        require(TranslateSettings.isUsableStorageRoot(dir)) { "folder is not writable" }
                        val moved = cache.relocateTo(dir)
                        TranslateSettings.setStorageRoot(activity, dir)
                        moved
                    }
                }
                storageBusy = false
                result.onSuccess { moved ->
                    storagePath = TranslateSettings.storageRoot(activity).absolutePath
                    storageIsDefault = TranslateSettings.isDefaultStorage(activity)
                    storageStatus = if (moved > 0) {
                        "تم نقل $moved ملف للمكان الجديد. افتح الفصل تاني عشان يترسم من هناك."
                    } else {
                        "تم اختيار المكان."
                    }
                    storageNeedsPermission = false
                    refreshSizes()
                }.onFailure { error ->
                    storageStatus = "المكان ده مش قابل للكتابة. اختَر مجلد تاني، أو امنح التطبيق صلاحية كل الملفات."
                    storageNeedsPermission = true
                    TranslateStore.record("storage change failed: ${error.message}")
                }
            }
        }
    }

    BackHandler(enabled = page != TranslateSettingsPage.ROOT) { page = TranslateSettingsPage.ROOT }

    SettingsSectionScaffold(
        title = page.title,
        onNavigateUp = {
            if (page == TranslateSettingsPage.ROOT) {
                activity.finish()
            } else {
                page = TranslateSettingsPage.ROOT
            }
        },
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                // The scaffold draws the bar over the content and hands its height down through
                // this inset; padding it before the scroll keeps the first row below the bar and
                // keeps it reachable, and lets the list scroll from the very top.
                .padding(
                    start = SettingsContentHorizontalPadding,
                    end = SettingsContentHorizontalPadding,
                    top = settingsContentTopInset(8.dp),
                )
                .verticalScroll(rememberScrollState())
                .padding(bottom = 24.dp),
        ) {
            when (page) {
                TranslateSettingsPage.ROOT -> SettingsPreferenceGroup(title = "") {
                    item {
                        SettingsActionPreference(
                            title = "ترجمة الصفحات",
                            summary = "التشغيل، لغة الصفحة، وقراءة النص",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_translate),
                            onClick = { page = TranslateSettingsPage.PAGES },
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "خط الترجمة وحجمها",
                            summary = "الخط والحجم والعرض العريض",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_format_size),
                            onClick = { page = TranslateSettingsPage.FONT },
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "محرك الترجمة ومفتاحه",
                            summary = "المحرك والمفتاح والاختبار",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_bolt),
                            onClick = { page = TranslateSettingsPage.ENGINE },
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "ترجمة الفصل كله",
                            summary = "الفصل كامل يترجم ويتحفظ للقراءة أوفلاين",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_list),
                            onClick = { page = TranslateSettingsPage.CHAPTER },
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "مكان ملفات الترجمة",
                            summary = "مكان حفظ الصفحات المترجمة",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_folder),
                            onClick = { page = TranslateSettingsPage.STORAGE },
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "سجل الترجمة",
                            summary = "نسخ السجل ومسح الصفحات المترجمة",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_history),
                            onClick = { page = TranslateSettingsPage.LOG },
                        )
                    }
                }

                TranslateSettingsPage.PAGES -> SettingsPreferenceGroup(title = "") {
                    item {
                        SettingsSwitchPreference(
                            title = "ترجمة الصفحات",
                            summary = "من ${sourceLanguage.englishName} إلى العربية. متوقفة افتراضياً.",
                            checked = enabled,
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_translate),
                            onCheckedChange = { value ->
                                enabled = value
                                TranslateSettings.setEnabled(activity, value)
                            },
                        )
                    }
                    if (currentManga != 0L) {
                        item {
                            var excluded by remember {
                                mutableStateOf(TranslateSettings.isMangaExcluded(activity, currentManga))
                            }
                            SettingsSwitchPreference(
                                title = "لا تترجم هذا المانجا",
                                summary = "اترك هذا العنوان بدون ترجمة حتى لو الترجمة شغالة.",
                                checked = excluded,
                                enabled = enabled,
                                icon = androidx.compose.ui.res.painterResource(R.drawable.ic_translate),
                                onCheckedChange = { value ->
                                    excluded = value
                                    TranslateSettings.setMangaExcluded(activity, currentManga, value)
                                },
                            )
                        }
                    }
                    item {
                        SettingsSwitchPreference(
                            title = "ترجمة تلقائية",
                            summary = "ترجم كل صفحة وهي بتتفتح.",
                            checked = auto,
                            enabled = enabled,
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_bolt),
                            onCheckedChange = { value ->
                                auto = value
                                TranslateSettings.setAuto(activity, value)
                            },
                        )
                    }
                    item {
                        SettingsSwitchPreference(
                            title = "تحميل الصفحات التالية",
                            summary = "ترجم الصفحتين اللي بعد الحالية قبل ما توصلهم.",
                            checked = prefetch > 0,
                            enabled = enabled,
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_history),
                            onCheckedChange = { value ->
                                prefetch = if (value) 2 else 0
                                TranslateSettings.setPrefetchCount(activity, prefetch)
                            },
                        )
                    }
                    item {
                        SettingsSwitchPreference(
                            title = "خلفية بلون البلونة",
                            summary = "ارسم لون البلونة الأصلي ورا النص العربي.",
                            checked = overlay,
                            enabled = enabled,
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_images),
                            onCheckedChange = { value ->
                                overlay = value
                                TranslateSettings.setOverlayBackground(activity, value)
                            },
                        )
                    }
                    item {
                        SettingsChoicePreference(
                            title = "لغة النص الأصلي",
                            value = sourceLanguage,
                            options = TranslateSettings.SourceLanguage.entries.map {
                                SettingsChoiceOption(it, it.arabicName + " — " + it.englishName)
                            },
                            summary = "الترجمة دايماً بتطلع بالعربي.",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_language),
                            onValueChange = { option ->
                                sourceLanguage = option
                                TranslateSettings.setSourceLanguage(activity, option)
                            },
                        )
                    }
                    item {
                        SettingsChoicePreference(
                            title = "قراءة النص من الصفحة",
                            value = cloudOcr,
                            options = listOf(
                                SettingsChoiceOption(false, "على الجهاز"),
                                SettingsChoiceOption(true, "سحابي (جوجل لينس)"),
                            ),
                            summary = if (cloudOcr) {
                                "صورة الصفحة بتتبعت لجوجل لينس."
                            } else {
                                "صورة الصفحة مش بتسيب الموبايل."
                            },
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_appearance),
                            onValueChange = { value ->
                                cloudOcr = value
                                TranslateSettings.setCloudOcr(activity, value)
                            },
                        )
                    }
                }

                TranslateSettingsPage.FONT -> SettingsPreferenceGroup(title = "") {
                    item {
                        SettingsChoicePreference(
                            title = "الخط",
                            value = fontChoice,
                            options = TranslateSettings.Font.entries
                                .filter { it != TranslateSettings.Font.USER }
                                .map { SettingsChoiceOption(it, fontLabel(it)) },
                            summary = "الخط اللي بيترسم بيه النص العربي.",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_format_size),
                            onValueChange = { option ->
                                fontChoice = option
                                TranslateSettings.setFont(activity, option)
                            },
                        )
                    }
                    item {
                        SettingsChoicePreference(
                            title = "حجم الترجمة",
                            value = sizeChoice,
                            options = listOf(
                                SettingsChoiceOption(TranslateSettings.Size.SMALL, "صغير"),
                                SettingsChoiceOption(TranslateSettings.Size.NORMAL, "عادي"),
                                SettingsChoiceOption(TranslateSettings.Size.LARGE, "كبير"),
                            ),
                            summary = "حجم النص جوه البالون.",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_format_size),
                            onValueChange = { option ->
                                sizeChoice = option
                                TranslateSettings.setSize(activity, option)
                            },
                        )
                    }
                    item {
                        SettingsSwitchPreference(
                            title = "خط عريض",
                            summary = "ارسم النص المترجم عريض بدل العادي.",
                            checked = bold,
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_format_size),
                            onCheckedChange = { value ->
                                bold = value
                                TranslateSettings.setBold(activity, value)
                            },
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = if (hasUserFont) "خطك المحمّل" else "خط من جهازك",
                            summary = when {
                                fontImportStatus.isNotEmpty() -> fontImportStatus
                                hasUserFont && fontChoice == TranslateSettings.Font.USER ->
                                    "مستخدَم دلوقتي. اضغط لاختيار خط تاني."
                                hasUserFont -> "خط محفوظ على الموبايل. اضغط لاستخدامه."
                                else -> "اختَر ملف خط من التخزين. بيفضل على الموبايل."
                            },
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_folder_file),
                            enabled = !importingFont,
                            onClick = { if (!importingFont) pickFontFile.launch(arrayOf("*/*")) },
                        )
                    }
                    if (hasUserFont) {
                        item {
                            SettingsActionPreference(
                                title = "إزالة خطك",
                                summary = "امسح الخط اللي اخترته وارجع لخط النظام.",
                                icon = androidx.compose.ui.res.painterResource(R.drawable.ic_delete),
                                enabled = !importingFont,
                                showChevron = false,
                                onClick = {
                                    if (!importingFont) {
                                        TranslateSettings.clearUserFont(activity)
                                        fontChoice = TranslateSettings.font(activity)
                                        userFontRevision++
                                        fontImportStatus = ""
                                    }
                                },
                            )
                        }
                    }
                    item {
                        SettingsActionPreference(
                            title = "تراخيص الخطوط المضمّنة",
                            summary = "SIL Open Font License 1.1",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_list),
                            onClick = { showFontLicences = true },
                        )
                    }
                    item {
                        FontPreview(
                            fontChoice = fontChoice,
                            scale = sizeChoice.scale,
                            bold = bold,
                            hasUserFont = hasUserFont,
                            revision = userFontRevision,
                            userFontFile = { TranslateSettings.userFontFile(activity) },
                            assets = activity.assets,
                        )
                    }
                }

                TranslateSettingsPage.ENGINE -> SettingsPreferenceGroup(title = "") {
                    item {
                        SettingsChoicePreference(
                            title = "المحرك",
                            value = engine,
                            options = listOf(
                                SettingsChoiceOption(TranslateEngine.FAST, "سريع (بدون مفتاح)"),
                                SettingsChoiceOption(TranslateEngine.AI, "ذكاء اصطناعي"),
                                SettingsChoiceOption(TranslateEngine.HYBRID, "هجين (الأسرع والأفضل)"),
                            ),
                            summary = "السريع مجاني وبدون مفتاح. الهجين بيرسم السريع الأول وبعدين يستبدله.",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_bolt),
                            onValueChange = { option ->
                                engine = option
                                TranslateSettings.setEngine(activity, option)
                            },
                        )
                    }
                    item {
                        SettingsTextInputPreference(
                            title = "مفتاح الذكاء الاصطناعي",
                            value = aiKey,
                            summary = "المفتاح بيتخزن على الموبايل بس، ومش بيتبعت لحد غير خدمة الترجمة اللي تختارها.",
                            placeholder = "API key",
                            isPassword = true,
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_key),
                            onValueChange = { value ->
                                aiKey = value
                                TranslateSettings.setAiKey(activity, value)
                            },
                        )
                    }
                    item {
                        SettingsChoicePreference(
                            title = "مزوّد الخدمة",
                            value = provider,
                            options = listOf(
                                SettingsChoiceOption(AiProvider.GEMINI, "Gemini"),
                                SettingsChoiceOption(AiProvider.OPENAI, "OpenAI-compatible"),
                            ),
                            summary = "Gemini بمفتاح Google AI Studio، أو أي خدمة بتتكلم OpenAI.",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_settings),
                            onValueChange = { option ->
                                provider = option
                                TranslateSettings.setAiProvider(activity, option)
                            },
                        )
                    }
                    item {
                        SettingsTextInputPreference(
                            title = "الموديل",
                            value = model,
                            placeholder = if (provider == AiProvider.GEMINI) {
                                TranslateSettings.DEFAULT_GEMINI_MODEL
                            } else {
                                TranslateSettings.DEFAULT_OPENAI_MODEL
                            },
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_settings),
                            onValueChange = { value ->
                                model = value
                                TranslateSettings.setAiModel(activity, value)
                            },
                        )
                    }
                    if (provider == AiProvider.OPENAI) {
                        item {
                            SettingsTextInputPreference(
                                title = "Endpoint",
                                value = endpoint,
                                placeholder = TranslateSettings.DEFAULT_OPENAI_ENDPOINT,
                                icon = androidx.compose.ui.res.painterResource(R.drawable.ic_settings),
                                onValueChange = { value ->
                                    endpoint = value
                                    TranslateSettings.setAiEndpoint(activity, value)
                                },
                            )
                        }
                    }
                    item {
                        SettingsActionPreference(
                            title = if (testing) "جاري الاختبار..." else "اختبار الترجمة",
                            summary = testResult.ifEmpty { "بيبعت جملة واحدة للمحرك ويتأكد إن المفتاح شغال." },
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_check),
                            enabled = !testing,
                            showChevron = false,
                            onClick = {
                                testing = true
                                testResult = "..."
                                val config = AiConfig(
                                    provider = provider,
                                    model = model.ifBlank {
                                        if (provider == AiProvider.GEMINI) {
                                            TranslateSettings.DEFAULT_GEMINI_MODEL
                                        } else {
                                            TranslateSettings.DEFAULT_OPENAI_MODEL
                                        }
                                    },
                                    endpoint = endpoint.ifBlank { TranslateSettings.DEFAULT_OPENAI_ENDPOINT },
                                    apiKey = aiKey,
                                )
                                scope.launch {
                                    testResult = try {
                                        val sample = AiTranslator().translateOne(
                                            config,
                                            "Whether it works or not, you should keep going at him!",
                                        )
                                        sample.ifBlank { "empty answer" }
                                    } catch (e: Throwable) {
                                        "failed: ${e.message}"
                                    } finally {
                                        testing = false
                                    }
                                }
                            },
                        )
                    }
                }

                TranslateSettingsPage.CHAPTER -> {
                    val chapter = remember { org.skepsun.kototoro.reader.mangatranslate.ReaderPageListHolder.pages }
                    val chapterState by TranslateRunner.chapterState.collectAsState()
                    SettingsPreferenceGroup(title = "") {
                        item {
                            SettingsInfoPreference(
                                title = "الفصل الحالي",
                                summary = when {
                                    chapter.isEmpty() -> "افتح فصل الأول، وبعدها ارجع هنا."
                                    chapterState?.running == true ->
                                        "اتترجم %d من %d صفحة%s".format(
                                            chapterState?.done ?: 0,
                                            chapterState?.total ?: chapter.size,
                                            if ((chapterState?.failed ?: 0) > 0) {
                                                " (فشل ${chapterState?.failed})"
                                            } else {
                                                ""
                                            },
                                        )
                                    else -> "%d صفحة جاهزة للترجمة. الشغل بيشتغل في الخلفية وانت بتقرا."
                                        .format(chapter.size)
                                },
                                icon = androidx.compose.ui.res.painterResource(R.drawable.ic_list),
                            )
                        }
                        if (chapter.isNotEmpty()) {
                            item {
                                SettingsActionPreference(
                                    title = "ترجمة الفصل كله",
                                    summary = if (engine == TranslateEngine.FAST) {
                                        "بيتحفظ على الموبايل، فتقراه مترجم وانت أوفلاين."
                                    } else {
                                        "الفصل كله بيترجم بالمحرك السريع، لأن حد الذكاء الاصطناعي اليومي مش بيكفي فصل كامل."
                                    },
                                    icon = androidx.compose.ui.res.painterResource(R.drawable.ic_translate),
                                    enabled = chapterState?.running != true,
                                    showChevron = false,
                                    onClick = { TranslateRunner.translateChapter(activity, chapter) },
                                )
                            }
                            if (chapterState?.running == true) {
                                item {
                                    SettingsActionPreference(
                                        title = "إلغاء",
                                        summary = "وقف ترجمة الفصل الجاري.",
                                        icon = androidx.compose.ui.res.painterResource(R.drawable.ic_delete),
                                        showChevron = false,
                                        onClick = { TranslateRunner.cancelChapter() },
                                    )
                                }
                            }
                        }
                    }
                }

                TranslateSettingsPage.STORAGE -> SettingsPreferenceGroup(title = "") {
                    item {
                        SettingsInfoPreference(
                            title = "المكان الحالي",
                            summary = if (storageIsDefault) "ذاكرة التطبيق" else storagePath,
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_folder),
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "تغيير المكان",
                            summary = storageStatus.ifEmpty { "اختَر مجلد من الموبايل، زي مكان تنزيل الفصول." },
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_folder_file),
                            enabled = !storageBusy,
                            showChevron = false,
                            onClick = { if (!storageBusy) pickStorageFolder.launch(null) },
                        )
                    }
                    if (!storageIsDefault) {
                        item {
                            SettingsActionPreference(
                                title = "رجوع لذاكرة التطبيق",
                                summary = "انقل ملفات الترجمة لمكان التطبيق الأساسي.",
                                icon = androidx.compose.ui.res.painterResource(R.drawable.ic_storage),
                                enabled = !storageBusy,
                                showChevron = false,
                                onClick = {
                                    if (!storageBusy) {
                                        storageBusy = true
                                        storageStatus = "جاري نقل ملفات الترجمة..."
                                        scope.launch {
                                            val result = withContext(Dispatchers.IO) {
                                                runCatching {
                                                    val target = TranslateSettings.defaultStorageRoot(activity)
                                                    val moved = cache.relocateTo(target)
                                                    TranslateSettings.setStorageRoot(activity, null)
                                                    moved
                                                }
                                            }
                                            storageBusy = false
                                            result.onSuccess { moved ->
                                                storagePath = TranslateSettings.storageRoot(activity).absolutePath
                                                storageIsDefault = true
                                                storageStatus = if (moved > 0) {
                                                    "تم نقل $moved ملف لذاكرة التطبيق. افتح الفصل تاني عشان يترسم من هناك."
                                                } else {
                                                    ""
                                                }
                                                refreshSizes()
                                            }.onFailure {
                                                storageStatus = "تعذّر النقل. الملفات لسه في مكانها."
                                            }
                                        }
                                    }
                                },
                            )
                        }
                    }
                    if (storageNeedsPermission) {
                        item {
                            SettingsActionPreference(
                                title = "صلاحية كل الملفات",
                                summary = "امنح التطبيق صلاحية الوصول لكل الملفات عشان يقدر يكتب في المجلد.",
                                icon = androidx.compose.ui.res.painterResource(R.drawable.ic_settings),
                                showChevron = false,
                                onClick = {
                                    runCatching {
                                        activity.startActivity(
                                            android.content.Intent(
                                                android.provider.Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION,
                                                android.net.Uri.parse("package:" + activity.packageName),
                                            ),
                                        )
                                    }
                                },
                            )
                        }
                    }
                }

                TranslateSettingsPage.LOG -> SettingsPreferenceGroup(title = "") {
                    item {
                        SettingsInfoPreference(
                            title = "الصفحات المترجمة",
                            summary = "%.1f ميجا (منها %.1f ميجا مثبتة)".format(
                                cacheSize / (1024f * 1024f),
                                pinnedSize / (1024f * 1024f),
                            ),
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_storage),
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "نسخ سجل الترجمة",
                            summary = "بيحط سجل الصفحات والتوقيتات على الحافظة.",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_copy),
                            showChevron = false,
                            onClick = {
                                runCatching {
                                    val clipboard = activity.getSystemService(
                                        android.content.Context.CLIPBOARD_SERVICE,
                                    ) as? android.content.ClipboardManager
                                    clipboard?.setPrimaryClip(
                                        android.content.ClipData.newPlainText(
                                            "translate trail",
                                            TranslateStore.trailText(),
                                        ),
                                    )
                                    android.widget.Toast.makeText(
                                        activity,
                                        "تم نسخ سجل الترجمة",
                                        android.widget.Toast.LENGTH_SHORT,
                                    ).show()
                                }
                            },
                        )
                    }
                    item {
                        SettingsActionPreference(
                            title = "مسح الصفحات المترجمة",
                            summary = "بيمسح الكاش. الفصول المترجمة في مجلدك مش بتتمسح.",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_delete),
                            showChevron = false,
                            onClick = {
                                cache.clear()
                                cacheSize = 0L
                                pinnedSize = 0L
                            },
                        )
                    }
                }
            }
        }
    }

    if (showFontLicences) {
        val text = remember {
            listOf("almarai", "amiri", "notonaskharabic", "scheherazade").joinToString("\n\n") { face ->
                activity.assets.open("fonts/licenses/$face.txt").bufferedReader().use { it.readText() }
            }
        }
        androidx.compose.material3.AlertDialog(
            onDismissRequest = { showFontLicences = false },
            title = { Text("تراخيص الخطوط") },
            text = { Text(text, modifier = Modifier.verticalScroll(rememberScrollState())) },
            confirmButton = {
                androidx.compose.material3.TextButton(onClick = { showFontLicences = false }) { Text("إغلاق") }
            },
        )
    }
}

private fun fontLabel(font: TranslateSettings.Font): String = when (font) {
    TranslateSettings.Font.SYSTEM -> "خط النظام"
    TranslateSettings.Font.ALMARAI -> "Almarai"
    TranslateSettings.Font.AMIRI -> "Amiri"
    TranslateSettings.Font.SCHEHERAZADE -> "Scheherazade New"
    TranslateSettings.Font.NOTO_NASKH -> "Noto Naskh"
    TranslateSettings.Font.USER -> "خطك"
}

@Composable
private fun FontPreview(
    fontChoice: TranslateSettings.Font,
    scale: Float,
    bold: Boolean,
    hasUserFont: Boolean,
    revision: Int,
    userFontFile: () -> java.io.File,
    assets: android.content.res.AssetManager,
) {
    val assetFonts = remember {
        mapOf(
            TranslateSettings.Font.ALMARAI to "fonts/almarai_bold.ttf",
            TranslateSettings.Font.AMIRI to "fonts/amiri_bold.ttf",
            TranslateSettings.Font.NOTO_NASKH to "fonts/noto_naskh_bold.ttf",
            TranslateSettings.Font.SCHEHERAZADE to "fonts/scheherazade_bold.ttf",
        )
    }
    val family = remember(fontChoice, revision) {
        val path = assetFonts[fontChoice]
        when {
            fontChoice == TranslateSettings.Font.USER -> runCatching {
                androidx.compose.ui.text.font.FontFamily(
                    androidx.compose.ui.text.font.Font(userFontFile()),
                )
            }.getOrDefault(androidx.compose.ui.text.font.FontFamily.Default)
            path == null -> androidx.compose.ui.text.font.FontFamily.Default
            else -> runCatching {
                androidx.compose.ui.text.font.FontFamily(
                    androidx.compose.ui.text.font.Font(path, assets),
                )
            }.getOrDefault(androidx.compose.ui.text.font.FontFamily.Default)
        }
    }
    Column(modifier = Modifier.fillMaxWidth().padding(16.dp)) {
        Text(
            "معاينة",
            style = MaterialTheme.typography.bodyMedium,
        )
        Text(
            "بسم الله الرحمن الرحيم",
            style = MaterialTheme.typography.bodyLarge.copy(
                fontFamily = family,
                fontWeight = if (bold) FontWeight.Bold else null,
                fontSize = (20f * scale).sp,
            ),
            modifier = Modifier.padding(top = 6.dp),
        )
        if (!hasUserFont && fontChoice == TranslateSettings.Font.USER) {
            Text(
                "مفيش خط محمّل، فبيترسم بخط النظام.",
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
    }
}
