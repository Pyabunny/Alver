import mark from "../../assets/favicon.svg?no-inline";

export function BrandMark({ size = 26 }: { size?: number }) {
  return <img className="alver-brand-mark" src={mark} width={size} height={size} alt="" />;
}
