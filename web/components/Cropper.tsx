"use client";

import { useRef, type KeyboardEvent, type PointerEvent } from "react";

import { CORNERS, move, resize, type Box, type Corner } from "../lib/crop.ts";

const STEP = 0.03;
const ARROWS: Record<string, [number, number]> = {
  ArrowLeft: [-STEP, 0],
  ArrowRight: [STEP, 0],
  ArrowUp: [0, -STEP],
  ArrowDown: [0, STEP],
};

interface Props {
  src: string;
  box: Box;
  onChange: (box: Box) => void;
  onError: () => void;
  areaLabel: string;
  handleLabel: string;
}

export function Cropper({ src, box, onChange, onError, areaLabel, handleLabel }: Props) {
  const frame = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; box: Box; corner: Corner | null }>(null);

  const apply = (from: Box, corner: Corner | null, dx: number, dy: number) =>
    onChange(corner ? resize(from, corner, dx, dy) : move(from, dx, dy));

  function start(event: PointerEvent, corner: Corner | null) {
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { x: event.clientX, y: event.clientY, box, corner };
  }

  function follow(event: PointerEvent) {
    const from = drag.current;
    const size = frame.current?.getBoundingClientRect();
    if (!from || !size) return;
    apply(
      from.box,
      from.corner,
      (event.clientX - from.x) / size.width,
      (event.clientY - from.y) / size.height,
    );
  }

  const stop = () => {
    drag.current = null;
  };

  function key(event: KeyboardEvent, corner: Corner | null) {
    const arrow = ARROWS[event.key];
    if (!arrow) return;
    event.preventDefault();
    event.stopPropagation();
    apply(box, corner, ...arrow);
  }

  const percent = (value: number) => `${value * 100}%`;

  return (
    // Screen coordinates: always left to right, whatever the language.
    <div className="cropper" dir="ltr">
      <div className="frame" ref={frame}>
        {/* A local preview of the chosen file: nothing to optimise. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={src} alt="" draggable={false} onError={onError} />
        <div
          className="box"
          role="group"
          tabIndex={0}
          aria-label={areaLabel}
          style={{
            left: percent(box.left),
            top: percent(box.top),
            width: percent(box.width),
            height: percent(box.height),
          }}
          onPointerDown={(event) => start(event, null)}
          onPointerMove={follow}
          onPointerUp={stop}
          onPointerCancel={stop}
          onKeyDown={(event) => key(event, null)}
        >
          {CORNERS.map((corner) => (
            <button
              key={corner}
              type="button"
              className={`handle ${corner}`}
              aria-label={`${handleLabel} (${corner})`}
              onPointerDown={(event) => start(event, corner)}
              onPointerMove={(event) => {
                event.stopPropagation();
                follow(event);
              }}
              onPointerUp={stop}
              onPointerCancel={stop}
              onKeyDown={(event) => key(event, corner)}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
