import { loadFont } from "@remotion/fonts";
import {
  AbsoluteFill,
  Easing,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

const ARABIC_WEIGHTS = ["400", "700", "800"] as const;

await Promise.all([
  ...ARABIC_WEIGHTS.flatMap((weight) => [
    loadFont({
      family: "VazirmatnArabic",
      url: staticFile(`fonts/vazirmatn-arabic-${weight}.woff2`),
      weight,
    }),
    loadFont({
      family: "VazirmatnLatin",
      url: staticFile(`fonts/vazirmatn-latin-${weight}.woff2`),
      weight,
    }),
  ]),
]);

const FONT = '"VazirmatnArabic", "VazirmatnLatin", sans-serif';

const COURSE_URL =
  "https://maktabkhooneh.org/course/یادگیری-ماشین-پایتون-mk1318/";
const FORMAT_PREFIX = "https://maktabkhooneh.org/course/";
const FORMAT_SUFFIX = "<slug>-mk<id>/";

const clamp = {
  extrapolateLeft: "clamp" as const,
  extrapolateRight: "clamp" as const,
};

const Backdrop: React.FC = () => {
  return (
    <AbsoluteFill
      style={{
        background:
          "radial-gradient(circle at 18% 14%, rgba(99, 102, 241, 0.26), transparent 40%), radial-gradient(circle at 84% 82%, rgba(34, 211, 238, 0.16), transparent 42%), linear-gradient(135deg, #060915 0%, #0b1120 55%, #090e1c 100%)",
      }}
    >
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(rgba(148, 163, 184, 0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(148, 163, 184, 0.045) 1px, transparent 1px)",
          backgroundSize: "56px 56px",
        }}
      />
    </AbsoluteFill>
  );
};

const Caption: React.FC<{
  frame: number;
  duration: number;
  text: string;
}> = ({ frame, duration, text }) => {
  const opacity = interpolate(
    frame,
    [0, 12, duration - 10, duration],
    [0, 1, 1, 0],
    clamp,
  );
  const translateY = interpolate(frame, [0, 12], [14, 0], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 24,
        display: "flex",
        justifyContent: "center",
        opacity,
        translate: `0px ${translateY}px`,
        zIndex: 30,
      }}
    >
      <div
        dir="rtl"
        lang="fa"
        style={{
          maxWidth: 980,
          borderRadius: 999,
          border: "1px solid rgba(148, 163, 184, 0.22)",
          background: "rgba(5, 9, 20, 0.84)",
          boxShadow: "0 18px 40px rgba(0, 0, 0, 0.42)",
          padding: "12px 30px",
          color: "#f1f5f9",
          fontFamily: FONT,
          fontSize: 25,
          fontWeight: 700,
          lineHeight: 1.8,
          backdropFilter: "blur(16px)",
        }}
      >
        {text}
      </div>
    </div>
  );
};

const AddressBar: React.FC<{ highlight: number; large?: boolean }> = ({
  highlight,
  large = false,
}) => {
  return (
    <div
      dir="ltr"
      style={{
        display: "flex",
        alignItems: "center",
        gap: large ? 14 : 10,
        height: large ? 68 : 26,
        borderRadius: large ? 18 : 13,
        border: `1px solid rgba(34, 211, 238, ${0.18 + highlight * 0.62})`,
        background: large ? "#0f172a" : "#f1f5f9",
        boxShadow:
          highlight > 0
            ? `0 0 0 ${large ? 4 : 2}px rgba(34, 211, 238, ${0.16 * highlight}), 0 0 28px rgba(34, 211, 238, ${0.34 * highlight})`
            : undefined,
        padding: large ? "0 20px" : "0 9px",
        color: large ? "#e2e8f0" : "#475569",
        fontFamily: FONT,
        fontSize: large ? 25 : 12.5,
        lineHeight: 1,
        whiteSpace: "nowrap",
        overflow: "hidden",
        width: large ? 980 : 760,
        boxSizing: "border-box",
      }}
    >
      <svg
        width={large ? 24 : 12}
        height={large ? 24 : 12}
        viewBox="0 0 24 24"
        fill="none"
        stroke={large ? "#67e8f9" : "#64748b"}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        style={{ flexShrink: 0 }}
      >
        <rect x="5" y="11" width="14" height="10" rx="2" />
        <path d="M8 11V8a4 4 0 0 1 8 0v3" />
      </svg>
      <span
        style={{
          overflow: "hidden",
          textOverflow: "ellipsis",
          flex: 1,
          fontWeight: large ? 700 : 500,
          letterSpacing: 0,
        }}
      >
        {COURSE_URL}
      </span>
      {large ? (
        <div
          dir="rtl"
          style={{
            flexShrink: 0,
            borderRadius: 999,
            background: "rgba(34, 211, 238, 0.16)",
            color: "#a5f3fc",
            padding: "5px 12px",
            fontFamily: FONT,
            fontSize: 18,
            fontWeight: 700,
          }}
        >
          کپی شد
        </div>
      ) : null}
    </div>
  );
};

const BrowserFrame: React.FC<{
  frame: number;
  addressHighlight: number;
}> = ({ frame, addressHighlight }) => {
  const opacity = interpolate(frame, [0, 18], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const scale = interpolate(frame, [0, 22], [0.94, 1], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const translateY = interpolate(frame, [0, 22], [24, 0], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });

  return (
    <div
      style={{
        position: "absolute",
        left: 80,
        top: 24,
        width: 1120,
        height: 672,
        borderRadius: 22,
        overflow: "hidden",
        border: "1px solid rgba(148, 163, 184, 0.24)",
        background: "#0f172a",
        boxShadow: "0 34px 80px rgba(0, 0, 0, 0.6)",
        opacity,
        scale,
        translate: `0px ${translateY}px`,
      }}
    >
      <div
        style={{
          height: 42,
          display: "flex",
          alignItems: "center",
          gap: 14,
          background: "linear-gradient(180deg, #1e293b 0%, #172033 100%)",
          borderBottom: "1px solid rgba(148, 163, 184, 0.14)",
          padding: "0 14px",
          boxSizing: "border-box",
        }}
      >
        <div style={{ display: "flex", gap: 8, flexShrink: 0 }}>
          {["#fb7185", "#fbbf24", "#34d399"].map((color) => (
            <span
              key={color}
              style={{
                width: 11,
                height: 11,
                borderRadius: 99,
                background: color,
                display: "block",
              }}
            />
          ))}
        </div>
        <div
          style={{
            flex: 1,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <AddressBar highlight={addressHighlight} />
        </div>
        <div style={{ width: 51, flexShrink: 0 }} />
      </div>
      <Img
        src={staticFile("course-page.png")}
        style={{
          width: "100%",
          height: 630,
          display: "block",
          objectFit: "cover",
          objectPosition: "top center",
        }}
      />
    </div>
  );
};

const SceneOpenCourse: React.FC = () => {
  const frame = useCurrentFrame();
  const highlight = interpolate(
    frame,
    [38, 54, 82, 96],
    [0, 1, 1, 0],
    clamp,
  );
  return (
    <AbsoluteFill>
      <BrowserFrame frame={frame} addressHighlight={highlight} />
      <Caption
        frame={frame}
        duration={96}
        text="۱. صفحه دوره را در مکتب‌خونه باز کنید."
      />
    </AbsoluteFill>
  );
};

const SceneCopyUrl: React.FC = () => {
  const frame = useCurrentFrame();
  const panelOpacity = interpolate(frame, [0, 16], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const panelScale = interpolate(frame, [0, 20], [0.95, 1], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const selection = interpolate(frame, [28, 62], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });
  const keycapOpacity = interpolate(frame, [50, 64], [0, 1], clamp);
  const keycapScale = spring({
    frame: frame - 50,
    fps: 30,
    config: { damping: 13, stiffness: 150, mass: 0.8 },
  });
  const copiedBadge = interpolate(frame, [66, 78], [0, 1], clamp);

  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          inset: 0,
          background: "rgba(4, 8, 18, 0.72)",
          opacity: panelOpacity,
        }}
      />
      <div
        style={{
          position: "absolute",
          left: 150,
          top: 210,
          width: 980,
          opacity: panelOpacity,
          scale: panelScale,
        }}
      >
        <div
          dir="rtl"
          lang="fa"
          style={{
            fontFamily: FONT,
            color: "#cbd5e1",
            fontSize: 26,
            fontWeight: 700,
            marginBottom: 18,
          }}
        >
          آدرس کامل صفحه در نوار آدرس مرورگر
        </div>
        <div style={{ position: "relative" }}>
          <AddressBar highlight={1} large />
          <div
            dir="ltr"
            style={{
              position: "absolute",
              left: 54,
              top: 18,
              height: 32,
              width: `${selection * 78}%`,
              maxWidth: 830,
              borderRadius: 6,
              background:
                "linear-gradient(90deg, rgba(59, 130, 246, 0.48), rgba(34, 211, 238, 0.42))",
              mixBlendMode: "screen",
              pointerEvents: "none",
            }}
          />
          <div
            style={{
              position: "absolute",
              left: 24,
              top: 86,
              display: "flex",
              alignItems: "center",
              gap: 12,
              opacity: keycapOpacity,
              scale: keycapScale,
              transformOrigin: "left center",
            }}
          >
            <div
              dir="ltr"
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                borderRadius: 14,
                border: "1px solid rgba(148, 163, 184, 0.3)",
                background: "rgba(15, 23, 42, 0.94)",
                boxShadow: "0 12px 30px rgba(0, 0, 0, 0.35)",
                padding: "10px 14px",
                color: "#e2e8f0",
                fontFamily: FONT,
                fontSize: 20,
                fontWeight: 700,
              }}
            >
              <span>Ctrl</span>
              <span style={{ color: "#64748b" }}>+</span>
              <span>C</span>
              <span
                style={{
                  marginLeft: 8,
                  color: "#67e8f9",
                  fontFamily: FONT,
                }}
              >
                کپی
              </span>
            </div>
          </div>
          <div
            dir="rtl"
            style={{
              marginTop: 20,
              display: "flex",
              alignItems: "center",
              gap: 10,
              fontFamily: FONT,
              fontSize: 24,
              fontWeight: 700,
              color: "#86efac",
              opacity: copiedBadge,
            }}
          >
            <span
              style={{
                display: "inline-flex",
                width: 30,
                height: 30,
                borderRadius: 99,
                alignItems: "center",
                justifyContent: "center",
                background: "rgba(34, 197, 94, 0.16)",
                border: "1px solid rgba(74, 222, 128, 0.35)",
              }}
            >
              ✓
            </span>
            لینک دوره در کلیپ‌بورد قرار گرفت
          </div>
        </div>
      </div>
      <Caption
        frame={frame}
        duration={96}
        text="۲. آدرس کامل صفحه را از نوار آدرس مرورگر کپی کنید."
      />
    </AbsoluteFill>
  );
};

const SceneValidFormat: React.FC = () => {
  const frame = useCurrentFrame();
  const cardOpacity = interpolate(frame, [0, 18], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const cardTranslate = interpolate(frame, [0, 22], [26, 0], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const highlight = interpolate(
    frame,
    [24, 44, 78, 92],
    [0, 1, 1, 0.7],
    clamp,
  );
  const pulseScale = 1 + highlight * 0.045;

  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          left: 110,
          top: 148,
          width: 1060,
          borderRadius: 28,
          border: "1px solid rgba(148, 163, 184, 0.22)",
          background: "rgba(9, 14, 28, 0.9)",
          boxShadow: "0 32px 80px rgba(0, 0, 0, 0.48)",
          padding: "34px 42px 38px",
          boxSizing: "border-box",
          opacity: cardOpacity,
          translate: `0px ${cardTranslate}px`,
        }}
      >
        <div
          dir="rtl"
          lang="fa"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 14,
            color: "#f8fafc",
            fontFamily: FONT,
            fontSize: 38,
            fontWeight: 800,
            lineHeight: 1.6,
          }}
        >
          <span
            style={{
              display: "inline-flex",
              width: 48,
              height: 48,
              borderRadius: 16,
              alignItems: "center",
              justifyContent: "center",
              background: "rgba(34, 211, 238, 0.12)",
              border: "1px solid rgba(34, 211, 238, 0.28)",
              color: "#67e8f9",
              fontSize: 26,
            }}
          >
            ✓
          </span>
          فرمت درست لینک دوره
        </div>
        <div
          dir="ltr"
          style={{
            marginTop: 28,
            borderRadius: 20,
            border: "1px solid rgba(148, 163, 184, 0.2)",
            background: "rgba(2, 6, 23, 0.72)",
            padding: "28px 26px",
            fontFamily: '"VazirmatnLatin", monospace',
            fontSize: 27,
            fontWeight: 700,
            color: "#dbeafe",
            lineHeight: 1.55,
            whiteSpace: "nowrap",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 4,
            overflow: "hidden",
          }}
        >
          <span>{FORMAT_PREFIX}</span>
          <span
            style={{
              display: "inline-block",
              borderRadius: 10,
              background: `rgba(34, 211, 238, ${0.12 + highlight * 0.18})`,
              border: "1px solid rgba(34, 211, 238, 0.48)",
              padding: "2px 12px 5px",
              color: "#67e8f9",
              scale: pulseScale,
            }}
          >
            {FORMAT_SUFFIX}
          </span>
        </div>
        <div
          dir="rtl"
          lang="fa"
          style={{
            marginTop: 24,
            display: "flex",
            flexWrap: "wrap",
            gap: 12,
            fontFamily: FONT,
            fontSize: 23,
            fontWeight: 700,
            color: "#cbd5e1",
          }}
        >
          <span
            style={{
              borderRadius: 999,
              background: "rgba(34, 211, 238, 0.1)",
              border: "1px solid rgba(34, 211, 238, 0.25)",
              padding: "6px 16px",
              color: "#a5f3fc",
            }}
          >
            mk
          </span>
          <span
            style={{
              borderRadius: 999,
              background: "rgba(168, 85, 247, 0.1)",
              border: "1px solid rgba(168, 85, 247, 0.25)",
              padding: "6px 16px",
              color: "#e9d5ff",
            }}
          >
            شماره دوره
          </span>
          <span style={{ padding: "6px 4px" }}>
            انتهای لینک باید شامل هر دو باشد
          </span>
        </div>
      </div>
      <Caption
        frame={frame}
        duration={100}
        text="۳. لینک درست به mk و شماره دوره ختم می‌شود."
      />
    </AbsoluteFill>
  );
};

const ScenePasteLink: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cardOpacity = interpolate(frame, [0, 18], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const cardTranslate = interpolate(frame, [0, 22], [24, 0], {
    ...clamp,
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const pasteProgress = interpolate(frame, [26, 72], [0, 1], {
    ...clamp,
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });
  const visibleChars = Math.round(COURSE_URL.length * pasteProgress);
  const shownUrl = COURSE_URL.slice(0, visibleChars);
  const inputGlow = interpolate(
    frame,
    [20, 32, 84, 130],
    [0, 1, 1, 0.35],
    clamp,
  );
  const checkScale = spring({
    frame: frame - 88,
    fps,
    config: { damping: 12, stiffness: 160, mass: 0.8 },
  });
  const checkOpacity = interpolate(frame, [86, 96], [0, 1], clamp);

  return (
    <AbsoluteFill>
      <div
        style={{
          position: "absolute",
          left: 170,
          top: 190,
          width: 940,
          borderRadius: 28,
          border: "1px solid rgba(148, 163, 184, 0.22)",
          background: "rgba(9, 14, 28, 0.92)",
          boxShadow: "0 32px 80px rgba(0, 0, 0, 0.5)",
          padding: "42px 46px 46px",
          boxSizing: "border-box",
          opacity: cardOpacity,
          translate: `0px ${cardTranslate}px`,
          direction: "rtl",
        }}
      >
        <div
          lang="fa"
          style={{
            fontFamily: FONT,
            fontSize: 30,
            fontWeight: 800,
            color: "#f8fafc",
            marginBottom: 20,
          }}
        >
          لینک دوره را در دانلودر بچسبان
        </div>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            borderRadius: 18,
            border: `1px solid rgba(34, 211, 238, ${0.25 + inputGlow * 0.55})`,
            background: "rgba(2, 6, 23, 0.78)",
            boxShadow: `0 0 0 ${4 * inputGlow}px rgba(34, 211, 238, 0.1), 0 0 34px rgba(34, 211, 238, ${0.2 * inputGlow})`,
            padding: "12px 16px",
            direction: "ltr",
          }}
        >
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: 99,
              background: "#22d3ee",
              boxShadow: "0 0 14px rgba(34, 211, 238, 0.8)",
              flexShrink: 0,
            }}
          />
          <div
            style={{
              flex: 1,
              minWidth: 0,
              height: 46,
              display: "flex",
              alignItems: "center",
              fontFamily: FONT,
              fontSize: 21,
              fontWeight: 600,
              color: "#e2e8f0",
              whiteSpace: "nowrap",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}
          >
            {shownUrl}
            {pasteProgress < 1 ? (
              <span
                style={{
                  display: "inline-block",
                  width: 2,
                  height: 28,
                  marginLeft: 2,
                  background: "#67e8f9",
                }}
              />
            ) : null}
          </div>
          <span
            dir="rtl"
            style={{
              flexShrink: 0,
              display: "inline-flex",
              width: 34,
              height: 34,
              borderRadius: 99,
              alignItems: "center",
              justifyContent: "center",
              border: "1px solid rgba(148, 163, 184, 0.28)",
              color: "#94a3b8",
              fontFamily: FONT,
              fontSize: 20,
              fontWeight: 800,
            }}
          >
            ؟
          </span>
        </div>
        <div
          style={{
            marginTop: 28,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 14,
            minHeight: 76,
            direction: "rtl",
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 14,
              opacity: checkOpacity,
              scale: checkScale,
              transformOrigin: "center",
              borderRadius: 999,
              border: "1px solid rgba(74, 222, 128, 0.35)",
              background: "rgba(34, 197, 94, 0.12)",
              padding: "10px 24px",
            }}
          >
            <span
              style={{
                display: "inline-flex",
                width: 44,
                height: 44,
                borderRadius: 99,
                alignItems: "center",
                justifyContent: "center",
                background: "rgba(34, 197, 94, 0.22)",
                color: "#86efac",
                fontSize: 26,
                fontWeight: 800,
              }}
            >
              ✓
            </span>
            <span
              lang="fa"
              style={{
                fontFamily: FONT,
                fontSize: 27,
                fontWeight: 800,
                color: "#bbf7d0",
              }}
            >
              لینک درست است؛ آماده دانلود
            </span>
          </div>
        </div>
      </div>
      <Caption
        frame={frame}
        duration={130}
        text="۴. همان لینک را در کادر دانلودر بچسبان و شروع کن."
      />
    </AbsoluteFill>
  );
};

export const CopyLinkGuideComposition = () => {
  return (
    <AbsoluteFill style={{ fontFamily: FONT, backgroundColor: "#060915" }}>
      <Backdrop />
      <Sequence durationInFrames={96}>
        <SceneOpenCourse />
      </Sequence>
      <Sequence from={96} durationInFrames={96}>
        <SceneCopyUrl />
      </Sequence>
      <Sequence from={192} durationInFrames={100}>
        <SceneValidFormat />
      </Sequence>
      <Sequence from={292} durationInFrames={128}>
        <ScenePasteLink />
      </Sequence>
    </AbsoluteFill>
  );
};
