import { useEffect, useRef, useState } from "react";

import { Button, Notice } from "../components/ui";

const MAX_WIDTH = 1280;

/** A live camera. Inside FullScreen it takes the room that is left. There is deliberately no file picker. */
export default function CameraCapture({ onTake, onCancel }: {
  onTake: (photo: Blob) => void;
  onCancel: () => void;
}) {
  const video = useRef<HTMLVideoElement>(null);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let stream: MediaStream | undefined;
    let closed = false;
    const stop = () => stream?.getTracks().forEach((track) => track.stop());

    void (async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: "user", width: { ideal: MAX_WIDTH } },
          audio: false,
        });
        if (closed) return stop();
        if (video.current) {
          video.current.srcObject = stream;
          await video.current.play();
        }
      } catch {
        if (!closed) {
          setError("The camera could not be opened. Allow camera access, then try again.");
        }
      }
    })();

    return () => {
      closed = true;
      stop();
    };
  }, []);

  const take = () => {
    const source = video.current;
    if (!source) return;
    const scale = Math.min(1, MAX_WIDTH / source.videoWidth);
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(source.videoWidth * scale);
    canvas.height = Math.round(source.videoHeight * scale);
    canvas.getContext("2d")?.drawImage(source, 0, 0, canvas.width, canvas.height);
    canvas.toBlob(
      (photo) => (photo ? onTake(photo) : setError("The photo could not be taken. Try again.")),
      "image/jpeg",
      0.85,
    );
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3">
      <Notice error={error} />
      {!error && (
        // Mirrored, like a phone's own front camera. The saved photo is not.
        <video
          ref={video}
          playsInline
          muted
          onLoadedMetadata={() => setReady(true)}
          className="min-h-0 w-full flex-1 -scale-x-100 rounded-md bg-ink object-contain"
        />
      )}
      <div className="flex gap-3">
        {!error && (
          <Button className="min-h-14 flex-1" disabled={!ready} onClick={take}>
            Take photo
          </Button>
        )}
        <Button variant="plain" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
