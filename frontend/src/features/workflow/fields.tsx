"use client";

import { TextArea as Field } from "@/components/ui/text-area";

/** The shared text area for the member's own words: written in whatever direction they use, and given as text. */
export function TextArea({
  onChange,
  ...props
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  rows?: number;
  maxLength?: number;
  required?: boolean;
  hint?: string;
  disabled?: boolean;
}) {
  return <Field dir="auto" onChange={(event) => onChange(event.target.value)} {...props} />;
}

/** The name of a field that is not a TextField or a SelectField, written like theirs. */
export const labelClass = "block text-sm font-semibold text-ink";
