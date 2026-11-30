"use client";

import { useEffect, useRef, useState } from "react";

interface Props {
  src: string;
  alt: string;
  zoomLabel: string;
  closeLabel: string;
}

// The photo of an offer: small in the list, full screen on a tap.
export function Photo({ src, alt, zoomLabel, closeLabel }: Props) {
  const [open, setOpen] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    if (!open) return;
    dialog.current?.showModal();
    const close = () => setOpen(false);
    window.addEventListener("popstate", close);
    return () => window.removeEventListener("popstate", close);
  }, [open]);

  function show() {
    // The phone's back button closes the photo, not the results.
    window.history.pushState({ ...window.history.state, zoom: true }, "");
    setOpen(true);
  }

  return (
    <>
      <button type="button" className="zoom" aria-label={`${zoomLabel}: ${alt}`} onClick={show}>
        {/* Already small files, served by our API. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={src} alt="" width={96} height={96} loading="lazy" decoding="async" />
      </button>
      {open && (
        <dialog
          ref={dialog}
          className="viewer"
          aria-label={alt}
          onCancel={(event) => {
            event.preventDefault();
            window.history.back();
          }}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={src} alt={alt} />
          <button type="button" onClick={() => window.history.back()}>
            {closeLabel}
          </button>
        </dialog>
      )}
    </>
  );
}
