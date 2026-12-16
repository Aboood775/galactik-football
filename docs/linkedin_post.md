# LinkedIn post (draft, technical)

> Before posting: the current demo uses Bundesliga clips (DFL data from Kaggle). Do not post that
> footage. Record your own 5-a-side match (high, fixed camera) and run it through Galactik Football.

---

## العربي

🎯 الكورة 8 بكسل… والكاميرا مش ثابتة… وعايز أطلّع تحليل يقارب الـ VAR. ده كان التحدي.

⚽ Galactik Football: من فيديو ماتش عادي لخريطة تكتيكية، واستحواذ لحظي، وسرعة كل لاعب، وأثر كل تمريرة. كله أوتوماتيك، وعلى لابتوب من غير GPU.

ودي الحكاية من جوه، لأن الصعب فعلاً مكانش الموديل 👇

🧱 الـ Pipeline:

1️⃣ Detection
YOLO11s متدرّب (fine-tuned) على 4 classes: لاعب، حارس، حكم، كورة، بـ imgsz=1280، لأن الكورة بتبقى 5–8 بكسل بس.
لو الكورة مااتلقطتش في الفريم كله، بيقسّم الصورة لـ tiles ويدوّر فيها (sliced inference)، والتقسيم ده بيشتغل بس وقت الحاجة عشان يوفّر وقت.
➡️ mAP50 = 0.91 (لاعبين 0.98، كورة 0.78)

2️⃣ Tracking
ByteTrack، وكل لاعب بياخد ID صغير ثابت. اللاعب اللي بيخرج من الكادر بيتحسب بس الوقت اللي كان ظاهر فيه، ومفيش أي مكان متخترع.

3️⃣ Team Assignment (Unsupervised)
SigLIP embeddings لصورة كل لاعب ← UMAP ← KMeans(2)، و majority vote على مسار كل لاعب عشان اللون مايفضلش يتغير.
والحارس بينضم للفريق الأقرب له في الملعب، مش للأقرب في اللون.
➡️ 99–100% على عينة صور متعلّمة يدوياً

4️⃣ Pitch → Meters (Homography)
YOLO11m-pose بيطلّع 32 نقطة على الملعب، وبعدين RANSAC homography لكل فريم، مع exponential smoothing. ولو الفريم مافيهوش نقط كفاية، بيستخدم آخر homography كويسة.
➡️ pose mAP50-95 = 0.97. وتكبير الموديل من s لـ m نزّل خطأ الـ reprojection للنص، من 1.7m لـ 0.85m.

5️⃣ Ball Tracking
Constant-velocity Kalman filter مع RTS smoother، و Mahalanobis gating بيرفض أي اكتشاف غلط للكورة.
مشكلة حقيقية واجهتني: بعد كورة طويلة، الفلتر كان بيفضل يرفض الكورة الحقيقية. الحل: re-initialization لما 3 قياسات مرفوضة يتفقوا مع بعض.
➡️ الكورة اتلقطت في 91% من الفريمات، والـ coverage بقى 100% بعد التصليح، بدل 69% قبله.

6️⃣ Possession = State Machine
كل فريم بياخد حالة من دول: held / in_flight / contested / unknown. الماسك لازم يفضل ماسك الكورة N فريم على الأقل عشان يتحسب، والفجوات القصيرة اللي الكورة بتختفي فيها بتتعدّى.
أهم درس في المشروع: سرعة الكورة كانت محسوبة من الـ homography اللي بيتهز، فطلعت 372 m/s 😅. الحل كان إني استخدمت طول اللاعب نفسه في الصورة كمسطرة، وده قياس محلي مش بيتأثر بأخطاء الـ homography.
➡️ الدقة طلعت من 72% لـ 94% على فريمات متعلّمة يدوياً (عينة صغيرة)

7️⃣ Tactics
- Voronoi space control: مين مسيطر على أنهي مساحة
- Pass-lane scoring: أفضل تمريرة = الزميل اللي بعيد عن الخصوم ومفيش خصم في طريق الكورة
- Passing network، وخط التسلل، والتشكيل
- أثر الكورة بيتخزن بالمتر، وبيتحوّل للصورة بـ inverse homography الفريم الحالي، فبيفضل ثابت على النجيلة حتى والكاميرا بتتحرك

⚙️ Engineering:
- كله شغال على لابتوب CPU بس (i5 جيل 7، من غير GPU)، والتدريب على Kaggle T4
- Two-pass pipeline عشان الفريمات ماتتخزنش كلها في الرامات
- 81 unit test للـ logic، وكل الأرقام في ملف YAML واحد

🔜 الجاي: تقرير بالـ AI بالعربي مبني على الإحصائيات بس، مع خطوة تحقق إن كل رقم في التقرير موجود فعلاً، و FastAPI، وتطبيق Flutter.

لو عندك أي خبرة في tracking أو re-ID في الرياضة، يهمني جداً أسمع رأيك 👇

#ComputerVision #DeepLearning #YOLO #ObjectTracking #KalmanFilter #SportsAnalytics #Python

---

## English

🎯 An 8-pixel ball. A camera that never stops moving. And I wanted near-VAR-level analysis on a laptop with no GPU.

⚽ Galactik Football turns a plain match video into a live tactical map, real-time possession, every player's speed and the trail of every pass. Fully automatic.

Here's what's inside, because the model was the easy part 👇

🧱 The pipeline

1️⃣ Detection: YOLO11s fine-tuned on player / goalkeeper / referee / ball at imgsz 1280 (the ball is 5–8 px). Sliced inference only when the full frame misses the ball. mAP50 0.91 (players 0.98, ball 0.78).

2️⃣ Tracking: ByteTrack with small stable display IDs. Off-screen time is never invented; stats count visible time only.

3️⃣ Unsupervised teams: SigLIP embeddings → UMAP → KMeans(2), majority vote per track. Goalkeepers join the team they stand closest to. 99–100% on a hand-labeled crop sample.

4️⃣ Pixels → meters: YOLO11m-pose finds 32 pitch landmarks → per-frame RANSAC homography, exponentially smoothed, last good one reused. Pose mAP50-95 0.97; going from s to m halved reprojection error (1.7 m → 0.85 m).

5️⃣ Ball: constant-velocity Kalman + RTS smoother with Mahalanobis gating. After long kicks it kept rejecting the real ball, so it now re-initialises when 3 rejected detections agree. Coverage after cleaning: 69% → 100%.

6️⃣ Possession as a state machine (held / in-flight / contested / unknown) with temporal persistence. Biggest lesson: ball speed derived from a jittery homography hit 372 m/s 😅. Using the players' own height as a local ruler fixed it: "who has the ball now" went from 72% to 94% on a small labeled sample.

7️⃣ Tactics: Voronoi space control, pass-lane scoring for the best pass, passing networks, offside line. The ball trail lives in pitch meters and is re-projected with the current frame's inverse homography, so it stays glued to the grass while the camera pans.

⚙️ Runs CPU-only on a 7th-gen i5 laptop (training on Kaggle T4). Two-pass pipeline so frames never sit in RAM. 81 unit tests, every threshold in one YAML.

🔜 Next: an Arabic AI match report grounded only on the computed stats (every number verified), FastAPI, and a Flutter app.

If you've worked on tracking or re-ID in sports, I'd love your take 👇

#ComputerVision #DeepLearning #YOLO #ObjectTracking #KalmanFilter #SportsAnalytics #Python
