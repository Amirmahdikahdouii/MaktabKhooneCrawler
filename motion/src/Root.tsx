import { Composition } from "remotion";
import { CopyLinkGuideComposition } from "./Composition";

export const RemotionRoot: React.FC = () => {
  return (
    <>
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
