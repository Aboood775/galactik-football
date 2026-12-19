import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_ar.dart';
import 'app_localizations_en.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'gen/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('ar'),
    Locale('en'),
  ];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'Galactik Football'**
  String get appTitle;

  /// No description provided for @navHome.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get navHome;

  /// No description provided for @navMatches.
  ///
  /// In en, this message translates to:
  /// **'Matches'**
  String get navMatches;

  /// No description provided for @navStats.
  ///
  /// In en, this message translates to:
  /// **'Stats'**
  String get navStats;

  /// No description provided for @navAccount.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get navAccount;

  /// No description provided for @navUpload.
  ///
  /// In en, this message translates to:
  /// **'Upload a match'**
  String get navUpload;

  /// No description provided for @greetingMorning.
  ///
  /// In en, this message translates to:
  /// **'Good morning'**
  String get greetingMorning;

  /// No description provided for @greetingEvening.
  ///
  /// In en, this message translates to:
  /// **'Good evening'**
  String get greetingEvening;

  /// No description provided for @greetingSub.
  ///
  /// In en, this message translates to:
  /// **'Captain'**
  String get greetingSub;

  /// No description provided for @latestMatch.
  ///
  /// In en, this message translates to:
  /// **'Latest match'**
  String get latestMatch;

  /// No description provided for @analysisReady.
  ///
  /// In en, this message translates to:
  /// **'Analysis ready'**
  String get analysisReady;

  /// No description provided for @versus.
  ///
  /// In en, this message translates to:
  /// **'{a} vs {b}'**
  String versus(String a, String b);

  /// No description provided for @teamA.
  ///
  /// In en, this message translates to:
  /// **'Team A'**
  String get teamA;

  /// No description provided for @teamB.
  ///
  /// In en, this message translates to:
  /// **'Team B'**
  String get teamB;

  /// No description provided for @possession.
  ///
  /// In en, this message translates to:
  /// **'Possession'**
  String get possession;

  /// No description provided for @completedPasses.
  ///
  /// In en, this message translates to:
  /// **'completed passes'**
  String get completedPasses;

  /// No description provided for @mostDistance.
  ///
  /// In en, this message translates to:
  /// **'most distance'**
  String get mostDistance;

  /// No description provided for @topSpeedKmh.
  ///
  /// In en, this message translates to:
  /// **'top speed km/h'**
  String get topSpeedKmh;

  /// No description provided for @seeFullAnalysis.
  ///
  /// In en, this message translates to:
  /// **'See full analysis'**
  String get seeFullAnalysis;

  /// No description provided for @thisWeek.
  ///
  /// In en, this message translates to:
  /// **'This week'**
  String get thisWeek;

  /// No description provided for @matchesCount.
  ///
  /// In en, this message translates to:
  /// **'matches'**
  String get matchesCount;

  /// No description provided for @kmRun.
  ///
  /// In en, this message translates to:
  /// **'km run'**
  String get kmRun;

  /// No description provided for @sprints.
  ///
  /// In en, this message translates to:
  /// **'sprints'**
  String get sprints;

  /// No description provided for @recentMatches.
  ///
  /// In en, this message translates to:
  /// **'Recent matches'**
  String get recentMatches;

  /// No description provided for @seeAll.
  ///
  /// In en, this message translates to:
  /// **'All'**
  String get seeAll;

  /// No description provided for @statusAnalyzing.
  ///
  /// In en, this message translates to:
  /// **'Analyzing {pct}%'**
  String statusAnalyzing(String pct);

  /// No description provided for @statusQueued.
  ///
  /// In en, this message translates to:
  /// **'Waiting in line'**
  String get statusQueued;

  /// No description provided for @statusReady.
  ///
  /// In en, this message translates to:
  /// **'Ready'**
  String get statusReady;

  /// No description provided for @statusFailed.
  ///
  /// In en, this message translates to:
  /// **'Failed'**
  String get statusFailed;

  /// No description provided for @pitchFive.
  ///
  /// In en, this message translates to:
  /// **'5-a-side'**
  String get pitchFive;

  /// No description provided for @pitchFull.
  ///
  /// In en, this message translates to:
  /// **'Full pitch'**
  String get pitchFull;

  /// No description provided for @pitchFiveSize.
  ///
  /// In en, this message translates to:
  /// **'40 × 20 m'**
  String get pitchFiveSize;

  /// No description provided for @pitchFullSize.
  ///
  /// In en, this message translates to:
  /// **'105 × 68 m'**
  String get pitchFullSize;

  /// No description provided for @justNow.
  ///
  /// In en, this message translates to:
  /// **'just now'**
  String get justNow;

  /// No description provided for @minutesAgo.
  ///
  /// In en, this message translates to:
  /// **'{n} min ago'**
  String minutesAgo(String n);

  /// No description provided for @hoursAgo.
  ///
  /// In en, this message translates to:
  /// **'{n} h ago'**
  String hoursAgo(String n);

  /// No description provided for @daysAgo.
  ///
  /// In en, this message translates to:
  /// **'{n} d ago'**
  String daysAgo(String n);

  /// No description provided for @uploadTitle.
  ///
  /// In en, this message translates to:
  /// **'Upload a new match'**
  String get uploadTitle;

  /// No description provided for @fromGallery.
  ///
  /// In en, this message translates to:
  /// **'From gallery'**
  String get fromGallery;

  /// No description provided for @recordNow.
  ///
  /// In en, this message translates to:
  /// **'Record now'**
  String get recordNow;

  /// No description provided for @chooseVideoTitle.
  ///
  /// In en, this message translates to:
  /// **'Choose the match video'**
  String get chooseVideoTitle;

  /// No description provided for @chooseVideoBody.
  ///
  /// In en, this message translates to:
  /// **'MP4, MOV or MKV from your phone or computer'**
  String get chooseVideoBody;

  /// No description provided for @changeVideo.
  ///
  /// In en, this message translates to:
  /// **'Change'**
  String get changeVideo;

  /// No description provided for @videoSizeMb.
  ///
  /// In en, this message translates to:
  /// **'{size} MB'**
  String videoSizeMb(String size);

  /// No description provided for @pitchType.
  ///
  /// In en, this message translates to:
  /// **'Pitch type'**
  String get pitchType;

  /// No description provided for @teams.
  ///
  /// In en, this message translates to:
  /// **'Teams'**
  String get teams;

  /// No description provided for @teamAHint.
  ///
  /// In en, this message translates to:
  /// **'First team name'**
  String get teamAHint;

  /// No description provided for @teamBHint.
  ///
  /// In en, this message translates to:
  /// **'Second team name'**
  String get teamBHint;

  /// No description provided for @uploadTip.
  ///
  /// In en, this message translates to:
  /// **'Best results: film from a high, fixed spot with the whole pitch in view and no zoom.'**
  String get uploadTip;

  /// No description provided for @startAnalysis.
  ///
  /// In en, this message translates to:
  /// **'Start analysis'**
  String get startAnalysis;

  /// No description provided for @uploading.
  ///
  /// In en, this message translates to:
  /// **'Uploading {pct}%'**
  String uploading(String pct);

  /// No description provided for @pickVideoFirst.
  ///
  /// In en, this message translates to:
  /// **'Choose a video first'**
  String get pickVideoFirst;

  /// No description provided for @processingTitle.
  ///
  /// In en, this message translates to:
  /// **'Analyzing the match'**
  String get processingTitle;

  /// No description provided for @timeLeft.
  ///
  /// In en, this message translates to:
  /// **'About {n} min left'**
  String timeLeft(String n);

  /// No description provided for @timeLeftSoon.
  ///
  /// In en, this message translates to:
  /// **'Almost done'**
  String get timeLeftSoon;

  /// No description provided for @timeLeftUnknown.
  ///
  /// In en, this message translates to:
  /// **'Estimating time…'**
  String get timeLeftUnknown;

  /// No description provided for @analyzingTitle.
  ///
  /// In en, this message translates to:
  /// **'We are analyzing the match'**
  String get analyzingTitle;

  /// No description provided for @canLeave.
  ///
  /// In en, this message translates to:
  /// **'You can close the app and come back later'**
  String get canLeave;

  /// No description provided for @stepUpload.
  ///
  /// In en, this message translates to:
  /// **'Video uploaded'**
  String get stepUpload;

  /// No description provided for @stepQueue.
  ///
  /// In en, this message translates to:
  /// **'Waiting in line'**
  String get stepQueue;

  /// No description provided for @stepDetect.
  ///
  /// In en, this message translates to:
  /// **'Tracking players and ball'**
  String get stepDetect;

  /// No description provided for @stepDraw.
  ///
  /// In en, this message translates to:
  /// **'Map and video'**
  String get stepDraw;

  /// No description provided for @stepFinalize.
  ///
  /// In en, this message translates to:
  /// **'Stats and report'**
  String get stepFinalize;

  /// No description provided for @done.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get done;

  /// No description provided for @backHome.
  ///
  /// In en, this message translates to:
  /// **'Back to home'**
  String get backHome;

  /// No description provided for @viewResults.
  ///
  /// In en, this message translates to:
  /// **'View results'**
  String get viewResults;

  /// No description provided for @failedTitle.
  ///
  /// In en, this message translates to:
  /// **'The analysis did not finish'**
  String get failedTitle;

  /// No description provided for @failedBody.
  ///
  /// In en, this message translates to:
  /// **'Try a shorter or clearer video, or upload it again.'**
  String get failedBody;

  /// No description provided for @resultsTitle.
  ///
  /// In en, this message translates to:
  /// **'Match result'**
  String get resultsTitle;

  /// No description provided for @tabMap.
  ///
  /// In en, this message translates to:
  /// **'Map'**
  String get tabMap;

  /// No description provided for @tabVideo.
  ///
  /// In en, this message translates to:
  /// **'Video'**
  String get tabVideo;

  /// No description provided for @tabSummary.
  ///
  /// In en, this message translates to:
  /// **'Summary'**
  String get tabSummary;

  /// No description provided for @tabPlayers.
  ///
  /// In en, this message translates to:
  /// **'Players'**
  String get tabPlayers;

  /// No description provided for @tabReport.
  ///
  /// In en, this message translates to:
  /// **'Report'**
  String get tabReport;

  /// No description provided for @passesCompleted.
  ///
  /// In en, this message translates to:
  /// **'Completed passes'**
  String get passesCompleted;

  /// No description provided for @distance.
  ///
  /// In en, this message translates to:
  /// **'Distance'**
  String get distance;

  /// No description provided for @spaceControl.
  ///
  /// In en, this message translates to:
  /// **'Space control'**
  String get spaceControl;

  /// No description provided for @matchReport.
  ///
  /// In en, this message translates to:
  /// **'Match report'**
  String get matchReport;

  /// No description provided for @readFullReport.
  ///
  /// In en, this message translates to:
  /// **'Read the full report'**
  String get readFullReport;

  /// No description provided for @analyzedSeconds.
  ///
  /// In en, this message translates to:
  /// **'{n} s analyzed'**
  String analyzedSeconds(String n);

  /// No description provided for @km.
  ///
  /// In en, this message translates to:
  /// **'km'**
  String get km;

  /// No description provided for @meters.
  ///
  /// In en, this message translates to:
  /// **'m'**
  String get meters;

  /// No description provided for @kmh.
  ///
  /// In en, this message translates to:
  /// **'km/h'**
  String get kmh;

  /// No description provided for @playerNumber.
  ///
  /// In en, this message translates to:
  /// **'Player #{id}'**
  String playerNumber(String id);

  /// No description provided for @goalkeeper.
  ///
  /// In en, this message translates to:
  /// **'Goalkeeper'**
  String get goalkeeper;

  /// No description provided for @visibleFor.
  ///
  /// In en, this message translates to:
  /// **'On screen {s} s'**
  String visibleFor(String s);

  /// No description provided for @playerCard.
  ///
  /// In en, this message translates to:
  /// **'Player card'**
  String get playerCard;

  /// No description provided for @topRunner.
  ///
  /// In en, this message translates to:
  /// **'Most distance'**
  String get topRunner;

  /// No description provided for @topSpeed.
  ///
  /// In en, this message translates to:
  /// **'Top speed'**
  String get topSpeed;

  /// No description provided for @passesOf.
  ///
  /// In en, this message translates to:
  /// **'of {n}'**
  String passesOf(String n);

  /// No description provided for @heatmap.
  ///
  /// In en, this message translates to:
  /// **'Heatmap'**
  String get heatmap;

  /// No description provided for @speedOverMatch.
  ///
  /// In en, this message translates to:
  /// **'Speed over the match'**
  String get speedOverMatch;

  /// No description provided for @averageSpeed.
  ///
  /// In en, this message translates to:
  /// **'Average {v} km/h'**
  String averageSpeed(String v);

  /// No description provided for @start.
  ///
  /// In en, this message translates to:
  /// **'Start'**
  String get start;

  /// No description provided for @end.
  ///
  /// In en, this message translates to:
  /// **'End'**
  String get end;

  /// No description provided for @noHeatmap.
  ///
  /// In en, this message translates to:
  /// **'On screen too briefly for a heatmap'**
  String get noHeatmap;

  /// No description provided for @trackIdNote.
  ///
  /// In en, this message translates to:
  /// **'This number is a tracking ID, not the shirt number'**
  String get trackIdNote;

  /// No description provided for @reportTitle.
  ///
  /// In en, this message translates to:
  /// **'Match report'**
  String get reportTitle;

  /// No description provided for @langAr.
  ///
  /// In en, this message translates to:
  /// **'عربي'**
  String get langAr;

  /// No description provided for @langEn.
  ///
  /// In en, this message translates to:
  /// **'EN'**
  String get langEn;

  /// No description provided for @reportFootnote.
  ///
  /// In en, this message translates to:
  /// **'Written from the match stats only, with no invented events.'**
  String get reportFootnote;

  /// No description provided for @matchesTitle.
  ///
  /// In en, this message translates to:
  /// **'Matches'**
  String get matchesTitle;

  /// No description provided for @deleteMatch.
  ///
  /// In en, this message translates to:
  /// **'Delete match'**
  String get deleteMatch;

  /// No description provided for @deleteConfirm.
  ///
  /// In en, this message translates to:
  /// **'The match and all its results will be deleted. This cannot be undone.'**
  String get deleteConfirm;

  /// No description provided for @cancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// No description provided for @delete.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get delete;

  /// No description provided for @deleted.
  ///
  /// In en, this message translates to:
  /// **'Match deleted'**
  String get deleted;

  /// No description provided for @statsTitle.
  ///
  /// In en, this message translates to:
  /// **'Stats'**
  String get statsTitle;

  /// No description provided for @totals.
  ///
  /// In en, this message translates to:
  /// **'All matches'**
  String get totals;

  /// No description provided for @avgPossession.
  ///
  /// In en, this message translates to:
  /// **'Average possession'**
  String get avgPossession;

  /// No description provided for @fastestPlayers.
  ///
  /// In en, this message translates to:
  /// **'Fastest players'**
  String get fastestPlayers;

  /// No description provided for @matchesAnalyzed.
  ///
  /// In en, this message translates to:
  /// **'matches analyzed'**
  String get matchesAnalyzed;

  /// No description provided for @accountTitle.
  ///
  /// In en, this message translates to:
  /// **'Account'**
  String get accountTitle;

  /// No description provided for @server.
  ///
  /// In en, this message translates to:
  /// **'Analysis server'**
  String get server;

  /// No description provided for @serverHelp.
  ///
  /// In en, this message translates to:
  /// **'Address of the computer running the analysis'**
  String get serverHelp;

  /// No description provided for @save.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get save;

  /// No description provided for @saved.
  ///
  /// In en, this message translates to:
  /// **'Saved'**
  String get saved;

  /// No description provided for @language.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get language;

  /// No description provided for @theme.
  ///
  /// In en, this message translates to:
  /// **'Appearance'**
  String get theme;

  /// No description provided for @themeSystem.
  ///
  /// In en, this message translates to:
  /// **'System'**
  String get themeSystem;

  /// No description provided for @themeLight.
  ///
  /// In en, this message translates to:
  /// **'Light'**
  String get themeLight;

  /// No description provided for @themeDark.
  ///
  /// In en, this message translates to:
  /// **'Dark'**
  String get themeDark;

  /// No description provided for @testConnection.
  ///
  /// In en, this message translates to:
  /// **'Test connection'**
  String get testConnection;

  /// No description provided for @connected.
  ///
  /// In en, this message translates to:
  /// **'Connected to the server'**
  String get connected;

  /// No description provided for @notConnected.
  ///
  /// In en, this message translates to:
  /// **'Can\'t reach the server'**
  String get notConnected;

  /// No description provided for @about.
  ///
  /// In en, this message translates to:
  /// **'About'**
  String get about;

  /// No description provided for @aboutBody.
  ///
  /// In en, this message translates to:
  /// **'Turns a football video into tracking, possession, passes, a tactical map and a match report.'**
  String get aboutBody;

  /// No description provided for @emptyMatchesTitle.
  ///
  /// In en, this message translates to:
  /// **'No matches yet'**
  String get emptyMatchesTitle;

  /// No description provided for @emptyMatchesBody.
  ///
  /// In en, this message translates to:
  /// **'Upload your first match and we\'ll give you the full analysis.'**
  String get emptyMatchesBody;

  /// No description provided for @uploadFirst.
  ///
  /// In en, this message translates to:
  /// **'Upload a match'**
  String get uploadFirst;

  /// No description provided for @errorTitle.
  ///
  /// In en, this message translates to:
  /// **'Something went wrong'**
  String get errorTitle;

  /// No description provided for @errorNetwork.
  ///
  /// In en, this message translates to:
  /// **'We can\'t reach the server. Check that it\'s running and the address is right.'**
  String get errorNetwork;

  /// No description provided for @errorServer.
  ///
  /// In en, this message translates to:
  /// **'The server returned an error. Try again in a bit.'**
  String get errorServer;

  /// No description provided for @errorTooBig.
  ///
  /// In en, this message translates to:
  /// **'The video is larger than allowed.'**
  String get errorTooBig;

  /// No description provided for @errorBadVideo.
  ///
  /// In en, this message translates to:
  /// **'This file type isn\'t supported.'**
  String get errorBadVideo;

  /// No description provided for @retry.
  ///
  /// In en, this message translates to:
  /// **'Try again'**
  String get retry;

  /// No description provided for @videoUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Video not available'**
  String get videoUnavailable;

  /// No description provided for @noPlayers.
  ///
  /// In en, this message translates to:
  /// **'No players with enough time on screen'**
  String get noPlayers;

  /// No description provided for @reportPending.
  ///
  /// In en, this message translates to:
  /// **'The report is not ready yet'**
  String get reportPending;

  /// No description provided for @filterActive.
  ///
  /// In en, this message translates to:
  /// **'Analyzing'**
  String get filterActive;

  /// No description provided for @distanceKm.
  ///
  /// In en, this message translates to:
  /// **'Distance (km)'**
  String get distanceKm;

  /// No description provided for @findOnWifi.
  ///
  /// In en, this message translates to:
  /// **'Find the laptop on Wi-Fi'**
  String get findOnWifi;

  /// No description provided for @searching.
  ///
  /// In en, this message translates to:
  /// **'Searching…'**
  String get searching;

  /// No description provided for @noServerFound.
  ///
  /// In en, this message translates to:
  /// **'Laptop not found. Put the phone and laptop on the same Wi-Fi and start the server with --lan.'**
  String get noServerFound;

  /// No description provided for @connectedTo.
  ///
  /// In en, this message translates to:
  /// **'Connected to {name}'**
  String connectedTo(String name);

  /// No description provided for @orTypeAddress.
  ///
  /// In en, this message translates to:
  /// **'Or type the address shown when the server starts:'**
  String get orTypeAddress;

  /// No description provided for @authSignIn.
  ///
  /// In en, this message translates to:
  /// **'Sign in'**
  String get authSignIn;

  /// No description provided for @authSignUp.
  ///
  /// In en, this message translates to:
  /// **'Create account'**
  String get authSignUp;

  /// No description provided for @authCreate.
  ///
  /// In en, this message translates to:
  /// **'Create account'**
  String get authCreate;

  /// No description provided for @authSignInSub.
  ///
  /// In en, this message translates to:
  /// **'Sign in to see your matches'**
  String get authSignInSub;

  /// No description provided for @authSignUpSub.
  ///
  /// In en, this message translates to:
  /// **'Your matches stay yours: only you see them'**
  String get authSignUpSub;

  /// No description provided for @authName.
  ///
  /// In en, this message translates to:
  /// **'Your name'**
  String get authName;

  /// No description provided for @authNameRequired.
  ///
  /// In en, this message translates to:
  /// **'Write your name'**
  String get authNameRequired;

  /// No description provided for @authEmail.
  ///
  /// In en, this message translates to:
  /// **'Email'**
  String get authEmail;

  /// No description provided for @authPassword.
  ///
  /// In en, this message translates to:
  /// **'Password (8+ characters)'**
  String get authPassword;

  /// No description provided for @authShowPassword.
  ///
  /// In en, this message translates to:
  /// **'Show password'**
  String get authShowPassword;

  /// No description provided for @authHidePassword.
  ///
  /// In en, this message translates to:
  /// **'Hide password'**
  String get authHidePassword;

  /// No description provided for @authForgot.
  ///
  /// In en, this message translates to:
  /// **'Forgot password?'**
  String get authForgot;

  /// No description provided for @authWrong.
  ///
  /// In en, this message translates to:
  /// **'Wrong email or password'**
  String get authWrong;

  /// No description provided for @authNotConfirmed.
  ///
  /// In en, this message translates to:
  /// **'Confirm your email first: open the link we sent you'**
  String get authNotConfirmed;

  /// No description provided for @authEmailTaken.
  ///
  /// In en, this message translates to:
  /// **'This email already has an account: sign in instead'**
  String get authEmailTaken;

  /// No description provided for @authWeakPassword.
  ///
  /// In en, this message translates to:
  /// **'Password must be at least 8 characters'**
  String get authWeakPassword;

  /// No description provided for @authBadEmail.
  ///
  /// In en, this message translates to:
  /// **'Check the email address'**
  String get authBadEmail;

  /// No description provided for @authRateLimited.
  ///
  /// In en, this message translates to:
  /// **'Too many tries. Wait a few minutes and try again'**
  String get authRateLimited;

  /// No description provided for @authCheckEmail.
  ///
  /// In en, this message translates to:
  /// **'We sent a confirmation link to {email}. Open it, then sign in.'**
  String authCheckEmail(String email);

  /// No description provided for @authResetSent.
  ///
  /// In en, this message translates to:
  /// **'We sent a password reset link to {email}.'**
  String authResetSent(String email);

  /// No description provided for @authEnterEmailFirst.
  ///
  /// In en, this message translates to:
  /// **'Write your email first'**
  String get authEnterEmailFirst;

  /// No description provided for @authExpired.
  ///
  /// In en, this message translates to:
  /// **'Your session ended. Sign in again'**
  String get authExpired;

  /// No description provided for @signOut.
  ///
  /// In en, this message translates to:
  /// **'Sign out'**
  String get signOut;

  /// No description provided for @signedInAs.
  ///
  /// In en, this message translates to:
  /// **'Signed in'**
  String get signedInAs;

  /// No description provided for @authNewPassword.
  ///
  /// In en, this message translates to:
  /// **'Set a new password'**
  String get authNewPassword;

  /// No description provided for @authNewPasswordSub.
  ///
  /// In en, this message translates to:
  /// **'You opened the reset link. Choose a new password for your account.'**
  String get authNewPasswordSub;

  /// No description provided for @authRepeatPassword.
  ///
  /// In en, this message translates to:
  /// **'Repeat the password'**
  String get authRepeatPassword;

  /// No description provided for @authPasswordsDiffer.
  ///
  /// In en, this message translates to:
  /// **'The two passwords are not the same'**
  String get authPasswordsDiffer;

  /// No description provided for @authSavePassword.
  ///
  /// In en, this message translates to:
  /// **'Save password'**
  String get authSavePassword;

  /// No description provided for @authPasswordChanged.
  ///
  /// In en, this message translates to:
  /// **'Password changed'**
  String get authPasswordChanged;

  /// No description provided for @formation.
  ///
  /// In en, this message translates to:
  /// **'Formation'**
  String get formation;

  /// No description provided for @formationHint.
  ///
  /// In en, this message translates to:
  /// **'From the players\' average positions, attacking upward'**
  String get formationHint;

  /// No description provided for @teamShape.
  ///
  /// In en, this message translates to:
  /// **'Width {width} m · depth {depth} m'**
  String teamShape(String width, String depth);
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['ar', 'en'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'ar':
      return AppLocalizationsAr();
    case 'en':
      return AppLocalizationsEn();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
