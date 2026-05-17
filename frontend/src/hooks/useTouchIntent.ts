import { useMemo } from "react";

export function useTouchIntent() {
  return useMemo(
    () => ({
      minTargetSize: 44,
      interaction: "touch-first"
    }),
    []
  );
}

