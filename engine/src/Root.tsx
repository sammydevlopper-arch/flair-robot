import { MyComposition, Sting, PicksComp, RapidComp, DeepComp, DeepPublicComp, BilanComp, QuizComp } from "./Composition";

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <MyComposition />
      <Sting />
      <PicksComp />
      <RapidComp />
      <DeepComp />
      <DeepPublicComp />
      <BilanComp />
      <QuizComp />
    </>
  );
};
