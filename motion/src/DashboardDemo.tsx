import {
  AbsoluteFill,
  Easing,
  Html5Audio,
  Img,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

// Seconds in the reel. The silent README cut shares the same cues.
const scenes = [
  [0, "مکتب‌خونه دانلود", "از لینک دوره تا ویدیوهای آفلاین"],
  [2, "لینک دوره رو وارد کن", "ویدیوهای هر فصل رو یکجا ببین"],
  [5, "ترتیب دانلود با توئه", "درس‌ها رو انتخاب کن و جابه‌جا کن"],
  [8, "دانلود شروع شد", "سرعت و حجم دانلود رو زنده ببین"],
  [13, "گزارش لحظه‌ای", "ببین کدوم درس‌ها ذخیره شدن"],
  [16, "دوره آماده‌ست!", "۴ ویدیو در ۲ پوشه، به ترتیب فصل‌ها"],
  [18, "مکتب‌خونه دانلود", "پروژه رو در گیت‌هاب ببین"],
] as const;

const shots = [
  [0, "initial"],
  [2.5, "paste"],
  [5, "ready"],
  [6.5, "plan"],
  [8, "8"],
  [9, "32"],
  [10, "56"],
  [11, "78"],
  [12, "94"],
  [13, "logs"],
  [16, "100"],
  [18, "initial"],
] as const;

const ease = (t: number, a: number, b: number) =>
  interpolate(t, [a, b], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });

function Pointer({ time }: { time: number }) {
  const actions = [
    [2.5, 245, 337],
    [4.5, 210, 397],
    [6.5, 165, 147],
    [7.65, 288, 327],
  ];
  const [click, x, y] = actions.find(([at]) => time < at + 0.38) ?? actions[3];
  const pulse = ease(time, click, click + 0.35);
  const move = ease(time, click - 0.65, click - 0.04);
  return (
    <div
      style={{
        position: "absolute",
        left: x + 60 * (1 - move),
        top: y + 40 * (1 - move),
        opacity: move * (1 - pulse),
      }}
    >
      <div
        style={{
          position: "absolute",
          borderRadius: "50%",
          border: "2px solid white",
          width: 60,
          height: 60,
          left: -30,
          top: -30,
          transform: `scale(${pulse})`,
        }}
      />
      <svg width="26" height="32" viewBox="0 0 26 32">
        <path
          d="M2 2L23 17L14 18L19 28L13 30L8 20L2 26Z"
          fill="white"
          stroke="#171333"
          strokeWidth="2"
        />
      </svg>
    </div>
  );
}

export function DashboardDemo() {
  const { width, height, fps, durationInFrames } = useVideoConfig();
  const wide = width > height;
  const frame = useCurrentFrame();
  const time = wide ? (18.6 * frame) / (durationInFrames - 1) : frame / fps;
  const index = scenes.filter(([at]) => time >= at).length - 1;
  const [start, title, subtitle] = scenes[index];
  const [shotAt, file] = shots.filter(([at]) => at <= time).slice(-1)[0];
  const intro = index === 0 || index === 6;
  const enter = wide || !start ? 1 : ease(time, start, start + 0.34);
  const color = index === 5 ? "#56f4cd" : "#b7acff";
  const zoom = wide ? 1 : 1 + 0.055 * ease(time, start, start + 2.4);
  const scale = wide ? 1 : 2.04;
  const progress = wide && index === 6 ? 0 : time / 20;
  return (
    <AbsoluteFill
      style={{
        background:
          "radial-gradient(ellipse at 14% 8%, #342373, transparent 60%), radial-gradient(ellipse at 90% 86%, #252266, transparent 57%), #07091b",
        fontFamily: "VazirmatnArabic,VazirmatnLatin,sans-serif",
        color: "white",
      }}
    >
      {!wide && <Html5Audio src={staticFile("audio/dashboard.mp3")} />}
      <AbsoluteFill
        style={{
          backgroundImage: "radial-gradient(#cccaff30 1px, transparent 2px)",
          backgroundSize: wide ? "20px 20px" : "42px 42px",
        }}
      />
      <div
        style={{
          position: "absolute",
          top: wide ? 115 : 147,
          left: wide ? 38 : 0,
          width: wide ? 410 : width,
          textAlign: "center",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: wide ? 10 : 20,
            fontSize: wide ? 18 : 40,
            fontWeight: 700,
          }}
        >
          <svg width={wide ? 38 : 84} viewBox="0 0 48 48">
            <defs>
              <linearGradient id="brand" x2="1" y2="1">
                <stop stopColor="#7065ff" />
                <stop offset="1" stopColor="#dc43fc" />
              </linearGradient>
            </defs>
            <rect width="48" height="48" rx="14" fill="url(#brand)" />
            <path
              d="M24 12V29M17 22L24 29L31 22M15 35H33"
              stroke="white"
              strokeWidth="3"
              strokeLinecap="round"
              fill="none"
            />
          </svg>
          MaktabKhoone Downloader
        </div>
        <div
          dir="rtl"
          style={{
            marginTop: wide ? 42 : 56,
            transform: `translateY(${30 * (1 - enter)}px)`,
            opacity: enter,
          }}
        >
          <div
            style={{
              fontSize: wide ? 40 : 94,
              fontWeight: 800,
              lineHeight: 1.5,
            }}
          >
            {title}
          </div>
          <div style={{ fontSize: wide ? 23 : 48, color, fontWeight: 700 }}>
            {intro && wide ? scenes[0][2] : subtitle}
          </div>
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          width: 440,
          height: 480,
          left: wide ? 486 : 540 - 220,
          top: wide ? 30 : 820,
          transform: `translateY(${65 * (1 - enter)}px) scale(${scale * (0.96 + 0.04 * enter)})`,
          overflow: "hidden",
          borderRadius: 26,
          outline: "1.5px solid #acaaff70",
          boxShadow: "0 18px 50px #02021c99",
          background: "#101323",
        }}
      >
        <div
          style={{
            transform: `scale(${zoom})`,
            transformOrigin: index === 1 ? "50% 80%" : "center",
          }}
        >
          <Img
            src={staticFile(`demo/${file}.png`)}
            style={{ display: "block", width: 440 }}
          />
          <Pointer time={time} />
          {!wide && (
            <AbsoluteFill
              style={{
                background: "#d6baff",
                opacity: 0.15 * (1 - ease(time, shotAt, shotAt + 0.22)),
              }}
            />
          )}
        </div>
      </div>
      <div
        style={{
          position: "absolute",
          left: wide ? 94 : 130,
          top: wide ? 362 : 1650,
          width: wide ? 300 : 820,
          display: "flex",
          gap: wide ? 5 : 12,
        }}
      >
        {scenes.map(([at], i) => (
          <div
            key={at}
            style={{
              height: wide ? 4 : 9,
              flex: 1,
              borderRadius: 20,
              background: "#ffffff26",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                height: "100%",
                background: color,
                width: `${100 * ease(progress * 20, at, scenes[i + 1]?.[0] ?? 20)}%`,
              }}
            />
          </div>
        ))}
      </div>
      {!wide && index === 6 && (
        <div
          style={{
            position: "absolute",
            top: 1700,
            width,
            textAlign: "center",
            fontSize: 32,
          }}
        >
          github.com/Amirmahdikahdouii/MaktabKhooneCrawler
        </div>
      )}
    </AbsoluteFill>
  );
}
