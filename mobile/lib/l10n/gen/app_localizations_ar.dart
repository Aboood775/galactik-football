// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Arabic (`ar`).
class AppLocalizationsAr extends AppLocalizations {
  AppLocalizationsAr([String locale = 'ar']) : super(locale);

  @override
  String get appTitle => 'Galactik Football';

  @override
  String get navHome => 'الرئيسية';

  @override
  String get navMatches => 'الماتشات';

  @override
  String get navStats => 'إحصائيات';

  @override
  String get navAccount => 'حسابي';

  @override
  String get navUpload => 'رفع ماتش';

  @override
  String get greetingMorning => 'صباح الخير';

  @override
  String get greetingEvening => 'مساء الخير';

  @override
  String get greetingSub => 'يا كابتن';

  @override
  String get latestMatch => 'آخر ماتش';

  @override
  String get analysisReady => 'التحليل جاهز';

  @override
  String versus(String a, String b) {
    return '$a ضد $b';
  }

  @override
  String get teamA => 'الفريق الأول';

  @override
  String get teamB => 'الفريق التاني';

  @override
  String get possession => 'الاستحواذ';

  @override
  String get completedPasses => 'تمريرة صحيحة';

  @override
  String get mostDistance => 'أكتر مسافة';

  @override
  String get topSpeedKmh => 'أعلى سرعة كم/س';

  @override
  String get seeFullAnalysis => 'شوف التحليل كامل';

  @override
  String get thisWeek => 'الأسبوع ده';

  @override
  String get matchesCount => 'ماتشات';

  @override
  String get kmRun => 'كم جري';

  @override
  String get sprints => 'سبرنت';

  @override
  String get recentMatches => 'آخر الماتشات';

  @override
  String get seeAll => 'الكل';

  @override
  String statusAnalyzing(String pct) {
    return 'بيتحلل $pct%';
  }

  @override
  String get statusQueued => 'مستني دوره';

  @override
  String get statusReady => 'جاهز';

  @override
  String get statusFailed => 'فشل';

  @override
  String get pitchFive => 'خماسي';

  @override
  String get pitchFull => 'ملعب كامل';

  @override
  String get pitchFiveSize => '40 × 20 متر';

  @override
  String get pitchFullSize => '105 × 68 متر';

  @override
  String get justNow => 'دلوقتي';

  @override
  String minutesAgo(String n) {
    return 'من $n دقيقة';
  }

  @override
  String hoursAgo(String n) {
    return 'من $n ساعة';
  }

  @override
  String daysAgo(String n) {
    return 'من $n يوم';
  }

  @override
  String get uploadTitle => 'رفع ماتش جديد';

  @override
  String get fromGallery => 'من الجاليري';

  @override
  String get recordNow => 'صوّر دلوقتي';

  @override
  String get chooseVideoTitle => 'اختار فيديو الماتش';

  @override
  String get chooseVideoBody => 'MP4 أو MOV أو MKV من الموبايل أو الكمبيوتر';

  @override
  String get changeVideo => 'غيّر';

  @override
  String videoSizeMb(String size) {
    return '$size ميجا';
  }

  @override
  String get pitchType => 'نوع الملعب';

  @override
  String get teams => 'الفريقين';

  @override
  String get teamAHint => 'اسم الفريق الأول';

  @override
  String get teamBHint => 'اسم الفريق التاني';

  @override
  String get uploadTip =>
      'أحسن نتيجة: صوّر من مكان عالي وثابت، والملعب كله باين، ومن غير زوم.';

  @override
  String get startAnalysis => 'ابدأ التحليل';

  @override
  String uploading(String pct) {
    return 'بيترفع $pct%';
  }

  @override
  String get pickVideoFirst => 'اختار فيديو الأول';

  @override
  String get processingTitle => 'الماتش بيتحلل';

  @override
  String timeLeft(String n) {
    return 'فاضل حوالي $n دقايق';
  }

  @override
  String get timeLeftSoon => 'قرب يخلص';

  @override
  String get timeLeftUnknown => 'بنحسب الوقت…';

  @override
  String get analyzingTitle => 'بنحلل الماتش';

  @override
  String get canLeave => 'تقدر تقفل التطبيق وترجع بعدين';

  @override
  String get stepUpload => 'رفع الفيديو';

  @override
  String get stepQueue => 'في الطابور';

  @override
  String get stepDetect => 'تتبع اللاعيبة والكورة';

  @override
  String get stepDraw => 'الخريطة والفيديو';

  @override
  String get stepFinalize => 'الإحصائيات والتقرير';

  @override
  String get done => 'تم';

  @override
  String get backHome => 'رجوع للرئيسية';

  @override
  String get viewResults => 'شوف النتيجة';

  @override
  String get failedTitle => 'التحليل ماكملش';

  @override
  String get failedBody => 'جرّب فيديو أقصر أو أوضح، أو ارفعه تاني.';

  @override
  String get resultsTitle => 'نتيجة الماتش';

  @override
  String get tabMap => 'الخريطة';

  @override
  String get tabVideo => 'الفيديو';

  @override
  String get tabSummary => 'ملخص';

  @override
  String get tabPlayers => 'اللاعيبة';

  @override
  String get tabReport => 'التقرير';

  @override
  String get passesCompleted => 'تمريرات صحيحة';

  @override
  String get distance => 'المسافة';

  @override
  String get spaceControl => 'السيطرة على المساحة';

  @override
  String get matchReport => 'تقرير الماتش';

  @override
  String get readFullReport => 'اقرا التقرير كامل';

  @override
  String analyzedSeconds(String n) {
    return '$n ثانية متحللة';
  }

  @override
  String get km => 'كم';

  @override
  String get meters => 'م';

  @override
  String get kmh => 'كم/س';

  @override
  String playerNumber(String id) {
    return 'لاعب #$id';
  }

  @override
  String get goalkeeper => 'حارس';

  @override
  String visibleFor(String s) {
    return 'ظاهر $s ثانية';
  }

  @override
  String get playerCard => 'كارت اللاعب';

  @override
  String get topRunner => 'الأكتر جري';

  @override
  String get topSpeed => 'أعلى سرعة';

  @override
  String passesOf(String n) {
    return 'من $n';
  }

  @override
  String get heatmap => 'الخريطة الحرارية';

  @override
  String get speedOverMatch => 'السرعة على مدار الماتش';

  @override
  String averageSpeed(String v) {
    return 'متوسط $v كم/س';
  }

  @override
  String get start => 'البداية';

  @override
  String get end => 'النهاية';

  @override
  String get noHeatmap => 'ظهر وقت قليل، مفيش خريطة حرارية';

  @override
  String get trackIdNote => 'الرقم ده رقم تتبع، مش رقم التيشيرت';

  @override
  String get reportTitle => 'تقرير الماتش';

  @override
  String get langAr => 'عربي';

  @override
  String get langEn => 'EN';

  @override
  String get reportFootnote =>
      'مكتوب من إحصائيات الماتش بس، من غير أي أحداث متألّفة.';

  @override
  String get matchesTitle => 'الماتشات';

  @override
  String get deleteMatch => 'امسح الماتش';

  @override
  String get deleteConfirm => 'الماتش وكل نتايجه هيتمسحوا ومش هيرجعوا.';

  @override
  String get cancel => 'إلغاء';

  @override
  String get delete => 'امسح';

  @override
  String get deleted => 'الماتش اتمسح';

  @override
  String get statsTitle => 'إحصائيات';

  @override
  String get totals => 'كل الماتشات';

  @override
  String get avgPossession => 'متوسط الاستحواذ';

  @override
  String get fastestPlayers => 'أسرع اللاعيبة';

  @override
  String get matchesAnalyzed => 'ماتشات متحللة';

  @override
  String get accountTitle => 'حسابي';

  @override
  String get server => 'سيرفر التحليل';

  @override
  String get serverHelp => 'عنوان الكمبيوتر اللي شغال عليه التحليل';

  @override
  String get save => 'احفظ';

  @override
  String get saved => 'اتحفظ';

  @override
  String get language => 'اللغة';

  @override
  String get theme => 'المظهر';

  @override
  String get themeSystem => 'زي الجهاز';

  @override
  String get themeLight => 'فاتح';

  @override
  String get themeDark => 'داكن';

  @override
  String get testConnection => 'جرّب الاتصال';

  @override
  String get connected => 'متصل بالسيرفر';

  @override
  String get notConnected => 'مش قادرين نوصل للسيرفر';

  @override
  String get about => 'عن التطبيق';

  @override
  String get aboutBody =>
      'بيحوّل فيديو الماتش لتتبع واستحواذ وتمريرات وخريطة تكتيكية وتقرير.';

  @override
  String get emptyMatchesTitle => 'لسه مفيش ماتشات';

  @override
  String get emptyMatchesBody => 'ارفع أول ماتش وهنطلعلك التحليل كامل.';

  @override
  String get uploadFirst => 'ارفع ماتش';

  @override
  String get errorTitle => 'حصلت مشكلة';

  @override
  String get errorNetwork =>
      'مش قادرين نوصل للسيرفر. اتأكد إنه شغال وإن العنوان صح.';

  @override
  String get errorServer => 'السيرفر رجّع غلط. جرّب تاني بعد شوية.';

  @override
  String get errorTooBig => 'الفيديو أكبر من المسموح.';

  @override
  String get errorBadVideo => 'نوع الملف ده مش مدعوم.';

  @override
  String get retry => 'جرّب تاني';

  @override
  String get videoUnavailable => 'الفيديو مش متاح';

  @override
  String get noPlayers => 'مفيش لاعيبة ظهروا وقت كفاية';

  @override
  String get reportPending => 'التقرير لسه مش جاهز';

  @override
  String get filterActive => 'بيتحلل';

  @override
  String get distanceKm => 'المسافة (كم)';

  @override
  String get findOnWifi => 'دوّر على اللابتوب على الواي فاي';

  @override
  String get searching => 'بندوّر…';

  @override
  String get noServerFound =>
      'مالقيناش اللابتوب. خلي الموبايل واللابتوب على نفس الواي فاي، وشغّل السيرفر بـ --lan.';

  @override
  String connectedTo(String name) {
    return 'متصل بـ $name';
  }

  @override
  String get orTypeAddress => 'أو اكتب العنوان اللي بيظهر لما السيرفر يشتغل:';

  @override
  String get authSignIn => 'دخول';

  @override
  String get authSignUp => 'حساب جديد';

  @override
  String get authCreate => 'اعمل الحساب';

  @override
  String get authSignInSub => 'ادخل عشان تشوف ماتشاتك';

  @override
  String get authSignUpSub => 'ماتشاتك ليك انت بس، محدش غيرك يشوفها';

  @override
  String get authName => 'اسمك';

  @override
  String get authNameRequired => 'اكتب اسمك';

  @override
  String get authEmail => 'الإيميل';

  @override
  String get authPassword => 'الباسورد (8 حروف أو أكتر)';

  @override
  String get authShowPassword => 'اظهر الباسورد';

  @override
  String get authHidePassword => 'اخفي الباسورد';

  @override
  String get authForgot => 'نسيت الباسورد؟';

  @override
  String get authWrong => 'الإيميل أو الباسورد غلط';

  @override
  String get authNotConfirmed =>
      'أكّد إيميلك الأول: افتح اللينك اللي بعتناهولك';

  @override
  String get authEmailTaken =>
      'الإيميل ده عليه حساب: ادخل بيه بدل ما تعمل جديد';

  @override
  String get authWeakPassword => 'الباسورد لازم يكون 8 حروف على الأقل';

  @override
  String get authBadEmail => 'اتأكد من الإيميل';

  @override
  String get authRateLimited => 'محاولات كتير. استنى كام دقيقة وجرّب تاني';

  @override
  String authCheckEmail(String email) {
    return 'بعتنا لينك تأكيد على $email. افتحه، وبعدين ادخل.';
  }

  @override
  String authResetSent(String email) {
    return 'بعتنا لينك لتغيير الباسورد على $email.';
  }

  @override
  String get authEnterEmailFirst => 'اكتب إيميلك الأول';

  @override
  String get authExpired => 'الجلسة خلصت. ادخل تاني';

  @override
  String get signOut => 'خروج';

  @override
  String get signedInAs => 'مسجّل دخول';

  @override
  String get authNewPassword => 'اختار باسورد جديد';

  @override
  String get authNewPasswordSub =>
      'فتحت لينك تغيير الباسورد. اختار باسورد جديد لحسابك.';

  @override
  String get authRepeatPassword => 'اكتب الباسورد تاني';

  @override
  String get authPasswordsDiffer => 'الباسوردين مش زي بعض';

  @override
  String get authSavePassword => 'احفظ الباسورد';

  @override
  String get authPasswordChanged => 'الباسورد اتغيّر';

  @override
  String get formation => 'التشكيل';

  @override
  String get formationHint => 'من متوسط أماكن اللاعيبة في الماتش، والهجوم لفوق';

  @override
  String teamShape(String width, String depth) {
    return 'العرض $widthم · العمق $depthم';
  }
}
