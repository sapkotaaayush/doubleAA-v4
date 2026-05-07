// Retro Win98-style button. Ported from the TypeScript snippet you provided;
// same class structure, same behavior. Used for primary actions across the app.
// Credit: https://jdan.github.io/98.css/#button

import { Slot } from "@radix-ui/react-slot";
import { forwardRef } from "react";
import { cn } from "@/lib/utils";

const Win98Button = forwardRef(function Win98Button(
  { className, asChild = false, variant = "default", ...props },
  ref
) {
  const Comp = asChild ? Slot : "button";

  // Two variants: default (silver, dark label) and destructive (same bevel,
  // but the text is painted red for delete/remove actions).
  const textColor =
    variant === "destructive"
      ? "text-transparent [text-shadow:0_0_#7a1d1d]"
      : "text-transparent [text-shadow:0_0_#222]";

  return (
    <Comp
      ref={ref}
      className={cn(
        "inline-flex items-center justify-center whitespace-nowrap font-mono text-xs -outline-offset-4",
        "[&_svg]:pointer-events-none [&_svg]:shrink-0",
        "focus:outline-dotted focus:outline-1 focus:outline-black",
        "focus-visible:outline-dotted focus-visible:outline-1 focus-visible:outline-black",
        textColor,
        "bg-[silver]",
        "disabled:[text-shadow:1px_1px_0_#fff] disabled:text-[grey]",
        "shadow-[inset_-1px_-1px_#0a0a0a,inset_1px_1px_#fff,inset_-2px_-2px_grey,inset_2px_2px_#dfdfdf]",
        "active:shadow-[inset_-1px_-1px_#ffffff,inset_1px_1px_#0a0a0a,inset_-2px_-2px_#dfdfdf,inset_2px_2px_#808080]",
        "disabled:shadow-[inset_-1px_-1px_#0a0a0a,inset_1px_1px_#fff,inset_-2px_-2px_grey,inset_2px_2px_#dfdfdf]",
        "h-8 px-4 min-w-[90px]",
        "transition-none",
        className
      )}
      {...props}
    />
  );
});

export { Win98Button };
