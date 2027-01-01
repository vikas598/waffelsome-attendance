import { useState } from "react";

import { Avatar, buttonClass, Notice } from "./ui";

const SIZE = 512;

/**
 * The middle square of a picture, as a small JPEG. Redrawing it also drops the location and
 * other details phones keep inside their photos.
 */
async function squareJpeg(file: File): Promise<Blob> {
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const side = Math.min(image.naturalWidth, image.naturalHeight);
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = Math.min(SIZE, side);
    const context = canvas.getContext("2d");
    if (!context) throw new Error("No canvas.");
    // A see-through picture would otherwise turn black.
    context.fillStyle = "white";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(
      image,
      (image.naturalWidth - side) / 2,
      (image.naturalHeight - side) / 2,
      side,
      side,
      0,
      0,
      canvas.width,
      canvas.height,
    );
    return await new Promise((resolve, reject) =>
      canvas.toBlob(
        (photo) => (photo ? resolve(photo) : reject(new Error("No photo."))),
        "image/jpeg",
        0.85,
      ),
    );
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Android's app opens only the gallery unless a button asks for the camera. Browsers offer both. */
const IN_APP = import.meta.env.MODE === "app";

/** The saved photo in a circle, with a button to add or change it. */
export default function PhotoInput({ name, src, disabled, onPick, onFail }: {
  name: string;
  src: string | null;
  disabled: boolean;
  onPick: (photo: Blob) => void;
  onFail: () => void;
}) {
  const [error, setError] = useState("");

  const choose = async (file: File) => {
    setError("");
    try {
      onPick(await squareJpeg(file));
    } catch {
      setError("That file could not be read as a picture. Choose a JPG or PNG.");
    }
  };

  const picker = (label: string, camera: boolean) => (
    // The box itself is hidden; the label is what is seen, tapped and focused.
    <label
      className={`${buttonClass("plain")} flex cursor-pointer items-center justify-center has-disabled:opacity-50 has-focus-visible:outline-3 has-focus-visible:outline-offset-2 has-focus-visible:outline-heading`}
    >
      {label}
      <input
        type="file"
        accept="image/*"
        capture={camera ? "user" : undefined}
        className="sr-only"
        disabled={disabled}
        onChange={(event) => {
          const file = event.target.files?.[0];
          // So that picking the same file again is noticed.
          event.target.value = "";
          if (file) void choose(file);
        }}
      />
    </label>
  );

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-4">
        <Avatar name={name} src={src} size="size-24 text-4xl" onFail={onFail} />
        <div className="flex flex-col gap-2">
          {IN_APP && picker("Take photo", true)}
          {picker(IN_APP ? "Choose photo" : src ? "Change photo" : "Add photo", false)}
        </div>
      </div>
      <Notice error={error} />
    </div>
  );
}
