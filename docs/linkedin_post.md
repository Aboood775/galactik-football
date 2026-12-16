# LinkedIn post (draft)

> Before posting: the current demo uses Bundesliga clips (DFL data from Kaggle). Do not post that
> footage. Record your own 5-a-side match (high, fixed camera) and run it through Koora AI.

---

## العربي

⚽ من فيديو ماتش عادي… لتحليل زي اللي بتشوفه في الاستوديوهات التحليلية.

بقالي فترة شغال على **Koora AI (كورة)**: سيستم بياخد فيديو ماتش ويطلّع منه تحليل كامل أوتوماتيك، من غير أي تدخل يدوي.

اللي بيعمله على الفيديو:
🔹 بيكتشف كل لاعب والحكام والكورة، ويدّي كل لاعب رقم ثابت ويتابعه طول الماتش
🔹 بيقسّم اللاعيبة لفريقين لوحده من لون التيشيرت، من غير ما حد يقوله مين في أنهي فريق
🔹 بيحوّل الصورة لخريطة تكتيكية من فوق، حتى والكاميرا بتتحرك وبتعمل زوم
🔹 بيحسب الاستحواذ لحظة بلحظة، وبيعرف مين ماسك الكورة ومين الكورة طايرة ليه
🔹 بيرسم أثر الكورة في كل تمريرة بلون الفريق اللي باصي
🔹 بيحسب لكل لاعب: المسافة اللي جراها، وأعلى سرعة، والسبرنتات، والـ heatmap
🔹 بيوضح مساحة كل فريق في الملعب، وبيقترح أفضل تمريرة للي ماسك الكورة

الجزء اللي فرق معايا فعلاً: المشاكل الحقيقية مش في الموديل نفسه. الكورة بتبقى نقطة صغيرة، والكاميرا مش ثابتة، واللاعيبة بيدخلوا ويخرجوا من الكادر. مثلاً، الاستحواذ في الأول كان بيطلع غلط، لأن سرعة الكورة كانت محسوبة بالغلط (وصلت لـ 372 م/ث 😅). لما غيّرت طريقة القياس واستخدمت طول اللاعب نفسه كمسطرة، الدقة طلعت من 72% لـ 94% على العينة اللي اختبرتها.

بالأرقام:
📊 اكتشاف اللاعبين: mAP50 = 0.98، والكورة 0.78، وده أصعب جزء لأنها بتبقى كام بكسل بس
📊 نقاط الملعب (32 نقطة): pose mAP50-95 = 0.97
💻 كله بيشتغل على لابتوب عادي من غير كارت شاشة، والتدريب كان على Kaggle مجاناً

🔧 لسه شغال على: دقة السرعات، وثبات أرقام اللاعبين، وتقرير مكتوب بالـ AI بالعربي بأسلوب المعلقين، وتطبيق موبايل ترفع عليه ماتشك وتاخد التحليل.

لو عندك فريق خماسي وعايزين تجربوه على ماتشكم، كلموني 👇

#ComputerVision #AI #SportsAnalytics #Football #MachineLearning #Python #YOLO

---

## English

⚽ From a plain match video to studio-style analysis, fully automatic.

I've been building **Koora AI**: drop in a football video, get back the analysis. No manual tagging.

What it does on every frame:
🔹 Detects players, referees and the ball, and keeps a stable ID on each player
🔹 Splits players into two teams on its own, from their kits
🔹 Maps everyone onto a top-down tactical view, even while the broadcast camera pans and zooms
🔹 Tracks possession live: who has the ball, and when it's travelling
🔹 Draws the ball's path on every pass, in the passing team's colour
🔹 Per player: distance covered, top speed, sprints, heatmap
🔹 Shows which team controls each zone of the pitch and suggests the best pass for the ball carrier

The interesting part wasn't the model. It was everything around it: a ball that's a few pixels wide, a camera that never stops moving, players walking in and out of frame. One example: possession was wrong at first because the ball's speed was computed through a shaky pitch mapping (372 m/s 😅). Measuring it against the players' own height brought "who has the ball right now" from 72% to 94% on my labeled sample.

Numbers:
📊 Player detection mAP50 0.98, ball 0.78 (the hard one)
📊 32-point pitch keypoints: pose mAP50-95 0.97
💻 Runs on a regular laptop CPU; models trained on free Kaggle GPUs

🔧 Next: better speed accuracy, steadier player IDs, an AI-written match report in Arabic, and a mobile app to upload your own match.

If you play 5-a-side and want your game analysed, reach out 👇

#ComputerVision #AI #SportsAnalytics #Football #MachineLearning #Python #YOLO
