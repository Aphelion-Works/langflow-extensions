import React, { forwardRef } from "react";
import SvgLlamaCpp from "./LlamaCpp";

export const LlamaCppIcon = forwardRef<
  SVGSVGElement,
  React.PropsWithChildren<{}>
>((props, ref) => {
  return <SvgLlamaCpp ref={ref} {...props} />;
});