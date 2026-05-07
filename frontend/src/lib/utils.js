// Tiny class-name helper used throughout the UI primitives.
// Combines clsx (conditional classes) with tailwind-merge (dedupe conflicts).
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}
