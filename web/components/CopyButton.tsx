"use client";

import { useState } from "react";

// Copy a published number, to paste it in WhatsApp, Viber or the contacts.
export function CopyButton({
  value,
  label,
  done,
}: {
  value: string;
  label: string;
  done: string;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      type="button"
      className="copy"
      onClick={() => {
        // Refused or absent (not HTTPS): the label stays, the number is visible.
        navigator.clipboard?.writeText(value).then(
          () => setCopied(true),
          () => setCopied(false),
        );
      }}
    >
      <span aria-live="polite">{copied ? done : label}</span>
    </button>
  );
}
