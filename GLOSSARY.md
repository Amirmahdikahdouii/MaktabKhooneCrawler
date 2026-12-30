# MaktabKhoone Downloader

A local web app that signs in to maktabkhooneh.org and saves the videos of a **Course** to local disk.

## Language

**Course**:
A maktabkhooneh.org course the user points the downloader at by sharing its URL; the unit of a **Download Job**.
_Avoid_: Package, playlist, class

**Video**:
A single lecture video belonging to a **Course**; the only content the downloader saves (no quizzes, attachments, audio, or subtitles).
_Avoid_: Session, clip, stream

**Lesson**:
An ordered unit entry inside a **Chapter** as MaktabKhoone presents it (lecture, quiz, attachment, etc.). A Lesson whose type is lecture/video is a **Video**; lesson order and title are preserved in the output layout.
_Avoid_: Unit, item

**Chapter**:
The ordered grouping of **Videos** within a **Course**, preserved as a folder in the output layout.
_Avoid_: Section, module, part

**Original hierarchy**:
The course → chapter → video structure and Persian titles exactly as MaktabKhoone presents them, sanitized only for the filesystem.
_Avoid_: Flat list, renamed files

**Credentials**:
The user's maktabkhooneh.org email/phone and password configured in the repo's `.env` file; used to establish a **Session**.
_Avoid_: Login, token, API key

**Session**:
An authenticated state with maktabkhooneh.org, obtained from **Credentials**, cached between runs, and renewed automatically when it is rejected.
_Avoid_: Cookie, token, login

**Enrollment**:
The registration of the account behind a **Session** in a **Course**, required before the course's **Videos** can be accessed.
_Avoid_: Signup, subscription, purchase

**Download Job**:
One persisted run that downloads the missing **Videos** of a single **Course**, together with its progress, per-Video state, and logs.
_Avoid_: Task, batch, queue item
