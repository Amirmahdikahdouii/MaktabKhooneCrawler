import { Composition } from "remotion";
import { CopyLinkGuideComposition } from "./Composition";
import { DashboardDemo } from "./DashboardDemo";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="DashboardReel"
        component={DashboardDemo}
        durationInFrames={600}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="DashboardReadme"
        component={DashboardDemo}
        durationInFrames={180}
        fps={15}
        width={960}
        height={540}
      />
      <Composition
        id="CopyCourseLinkGuide"
        component={CopyLinkGuideComposition}
        durationInFrames={420}
        fps={30}
        width={1280}
        height={720}
      />
    </>
  );
};
