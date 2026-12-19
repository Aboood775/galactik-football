// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appTitle => 'Galactik Football';

  @override
  String get navHome => 'Home';

  @override
  String get navMatches => 'Matches';

  @override
  String get navStats => 'Stats';

  @override
  String get navAccount => 'Account';

  @override
  String get navUpload => 'Upload a match';

  @override
  String get greetingMorning => 'Good morning';

  @override
  String get greetingEvening => 'Good evening';

  @override
  String get greetingSub => 'Captain';

  @override
  String get latestMatch => 'Latest match';

  @override
  String get analysisReady => 'Analysis ready';

  @override
  String versus(String a, String b) {
    return '$a vs $b';
  }

  @override
  String get teamA => 'Team A';

  @override
  String get teamB => 'Team B';

  @override
  String get possession => 'Possession';

  @override
  String get completedPasses => 'completed passes';

  @override
  String get mostDistance => 'most distance';

  @override
  String get topSpeedKmh => 'top speed km/h';

  @override
  String get seeFullAnalysis => 'See full analysis';

  @override
  String get thisWeek => 'This week';

  @override
  String get matchesCount => 'matches';

  @override
  String get kmRun => 'km run';

  @override
  String get sprints => 'sprints';

  @override
  String get recentMatches => 'Recent matches';

  @override
  String get seeAll => 'All';

  @override
  String statusAnalyzing(String pct) {
    return 'Analyzing $pct%';
  }

  @override
  String get statusQueued => 'Waiting in line';

  @override
  String get statusReady => 'Ready';

  @override
  String get statusFailed => 'Failed';

  @override
  String get pitchFive => '5-a-side';

  @override
  String get pitchFull => 'Full pitch';

  @override
  String get pitchFiveSize => '40 × 20 m';

  @override
  String get pitchFullSize => '105 × 68 m';

  @override
  String get justNow => 'just now';

  @override
  String minutesAgo(String n) {
    return '$n min ago';
  }

  @override
  String hoursAgo(String n) {
    return '$n h ago';
  }

  @override
  String daysAgo(String n) {
    return '$n d ago';
  }

  @override
  String get uploadTitle => 'Upload a new match';

  @override
  String get fromGallery => 'From gallery';

  @override
  String get recordNow => 'Record now';

  @override
  String get chooseVideoTitle => 'Choose the match video';

  @override
  String get chooseVideoBody => 'MP4, MOV or MKV from your phone or computer';

  @override
  String get changeVideo => 'Change';

  @override
  String videoSizeMb(String size) {
    return '$size MB';
  }

  @override
  String get pitchType => 'Pitch type';

  @override
  String get teams => 'Teams';

  @override
  String get teamAHint => 'First team name';

  @override
  String get teamBHint => 'Second team name';

  @override
  String get uploadTip =>
      'Best results: film from a high, fixed spot with the whole pitch in view and no zoom.';

  @override
  String get startAnalysis => 'Start analysis';

  @override
  String uploading(String pct) {
    return 'Uploading $pct%';
  }

  @override
  String get pickVideoFirst => 'Choose a video first';

  @override
  String get processingTitle => 'Analyzing the match';

  @override
  String timeLeft(String n) {
    return 'About $n min left';
  }

  @override
  String get timeLeftSoon => 'Almost done';

  @override
  String get timeLeftUnknown => 'Estimating time…';

  @override
  String get analyzingTitle => 'We are analyzing the match';

  @override
  String get canLeave => 'You can close the app and come back later';

  @override
  String get stepUpload => 'Video uploaded';

  @override
  String get stepQueue => 'Waiting in line';

  @override
  String get stepDetect => 'Tracking players and ball';

  @override
  String get stepDraw => 'Map and video';

  @override
  String get stepFinalize => 'Stats and report';

  @override
  String get done => 'Done';

  @override
  String get backHome => 'Back to home';

  @override
  String get viewResults => 'View results';

  @override
  String get failedTitle => 'The analysis did not finish';

  @override
  String get failedBody =>
      'Try a shorter or clearer video, or upload it again.';

  @override
  String get resultsTitle => 'Match result';

  @override
  String get tabMap => 'Map';

  @override
  String get tabVideo => 'Video';

  @override
  String get tabSummary => 'Summary';

  @override
  String get tabPlayers => 'Players';

  @override
  String get tabReport => 'Report';

  @override
  String get passesCompleted => 'Completed passes';

  @override
  String get distance => 'Distance';

  @override
  String get spaceControl => 'Space control';

  @override
  String get matchReport => 'Match report';

  @override
  String get readFullReport => 'Read the full report';

  @override
  String analyzedSeconds(String n) {
    return '$n s analyzed';
  }

  @override
  String get km => 'km';

  @override
  String get meters => 'm';

  @override
  String get kmh => 'km/h';

  @override
  String playerNumber(String id) {
    return 'Player #$id';
  }

  @override
  String get goalkeeper => 'Goalkeeper';

  @override
  String visibleFor(String s) {
    return 'On screen $s s';
  }

  @override
  String get playerCard => 'Player card';

  @override
  String get topRunner => 'Most distance';

  @override
  String get topSpeed => 'Top speed';

  @override
  String passesOf(String n) {
    return 'of $n';
  }

  @override
  String get heatmap => 'Heatmap';

  @override
  String get speedOverMatch => 'Speed over the match';

  @override
  String averageSpeed(String v) {
    return 'Average $v km/h';
  }

  @override
  String get start => 'Start';

  @override
  String get end => 'End';

  @override
  String get noHeatmap => 'On screen too briefly for a heatmap';

  @override
  String get trackIdNote =>
      'This number is a tracking ID, not the shirt number';

  @override
  String get reportTitle => 'Match report';

  @override
  String get langAr => 'عربي';

  @override
  String get langEn => 'EN';

  @override
  String get reportFootnote =>
      'Written from the match stats only, with no invented events.';

  @override
  String get matchesTitle => 'Matches';

  @override
  String get deleteMatch => 'Delete match';

  @override
  String get deleteConfirm =>
      'The match and all its results will be deleted. This cannot be undone.';

  @override
  String get cancel => 'Cancel';

  @override
  String get delete => 'Delete';

  @override
  String get deleted => 'Match deleted';

  @override
  String get statsTitle => 'Stats';

  @override
  String get totals => 'All matches';

  @override
  String get avgPossession => 'Average possession';

  @override
  String get fastestPlayers => 'Fastest players';

  @override
  String get matchesAnalyzed => 'matches analyzed';

  @override
  String get accountTitle => 'Account';

  @override
  String get server => 'Analysis server';

  @override
  String get serverHelp => 'Address of the computer running the analysis';

  @override
  String get save => 'Save';

  @override
  String get saved => 'Saved';

  @override
  String get language => 'Language';

  @override
  String get theme => 'Appearance';

  @override
  String get themeSystem => 'System';

  @override
  String get themeLight => 'Light';

  @override
  String get themeDark => 'Dark';

  @override
  String get testConnection => 'Test connection';

  @override
  String get connected => 'Connected to the server';

  @override
  String get notConnected => 'Can\'t reach the server';

  @override
  String get about => 'About';

  @override
  String get aboutBody =>
      'Turns a football video into tracking, possession, passes, a tactical map and a match report.';

  @override
  String get emptyMatchesTitle => 'No matches yet';

  @override
  String get emptyMatchesBody =>
      'Upload your first match and we\'ll give you the full analysis.';

  @override
  String get uploadFirst => 'Upload a match';

  @override
  String get errorTitle => 'Something went wrong';

  @override
  String get errorNetwork =>
      'We can\'t reach the server. Check that it\'s running and the address is right.';

  @override
  String get errorServer => 'The server returned an error. Try again in a bit.';

  @override
  String get errorTooBig => 'The video is larger than allowed.';

  @override
  String get errorBadVideo => 'This file type isn\'t supported.';

  @override
  String get retry => 'Try again';

  @override
  String get videoUnavailable => 'Video not available';

  @override
  String get noPlayers => 'No players with enough time on screen';

  @override
  String get reportPending => 'The report is not ready yet';

  @override
  String get filterActive => 'Analyzing';

  @override
  String get distanceKm => 'Distance (km)';

  @override
  String get findOnWifi => 'Find the laptop on Wi-Fi';

  @override
  String get searching => 'Searching…';

  @override
  String get noServerFound =>
      'Laptop not found. Put the phone and laptop on the same Wi-Fi and start the server with --lan.';

  @override
  String connectedTo(String name) {
    return 'Connected to $name';
  }

  @override
  String get orTypeAddress =>
      'Or type the address shown when the server starts:';

  @override
  String get authSignIn => 'Sign in';

  @override
  String get authSignUp => 'Create account';

  @override
  String get authCreate => 'Create account';

  @override
  String get authSignInSub => 'Sign in to see your matches';

  @override
  String get authSignUpSub => 'Your matches stay yours: only you see them';

  @override
  String get authName => 'Your name';

  @override
  String get authNameRequired => 'Write your name';

  @override
  String get authEmail => 'Email';

  @override
  String get authPassword => 'Password (8+ characters)';

  @override
  String get authShowPassword => 'Show password';

  @override
  String get authHidePassword => 'Hide password';

  @override
  String get authForgot => 'Forgot password?';

  @override
  String get authWrong => 'Wrong email or password';

  @override
  String get authNotConfirmed =>
      'Confirm your email first: open the link we sent you';

  @override
  String get authEmailTaken =>
      'This email already has an account: sign in instead';

  @override
  String get authWeakPassword => 'Password must be at least 8 characters';

  @override
  String get authBadEmail => 'Check the email address';

  @override
  String get authRateLimited =>
      'Too many tries. Wait a few minutes and try again';

  @override
  String authCheckEmail(String email) {
    return 'We sent a confirmation link to $email. Open it, then sign in.';
  }

  @override
  String authResetSent(String email) {
    return 'We sent a password reset link to $email.';
  }

  @override
  String get authEnterEmailFirst => 'Write your email first';

  @override
  String get authExpired => 'Your session ended. Sign in again';

  @override
  String get signOut => 'Sign out';

  @override
  String get signedInAs => 'Signed in';

  @override
  String get authNewPassword => 'Set a new password';

  @override
  String get authNewPasswordSub =>
      'You opened the reset link. Choose a new password for your account.';

  @override
  String get authRepeatPassword => 'Repeat the password';

  @override
  String get authPasswordsDiffer => 'The two passwords are not the same';

  @override
  String get authSavePassword => 'Save password';

  @override
  String get authPasswordChanged => 'Password changed';

  @override
  String get formation => 'Formation';

  @override
  String get formationHint =>
      'From the players\' average positions, attacking upward';

  @override
  String teamShape(String width, String depth) {
    return 'Width $width m · depth $depth m';
  }
}
