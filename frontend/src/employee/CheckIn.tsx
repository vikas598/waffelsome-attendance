import { useEffect, useState } from "react";

import { api, ApiError } from "../api/client";
import FullScreen from "../components/FullScreen";
import { useAction } from "../components/hooks";
import { Waffle } from "../components/Loader";
import { Button, Notice } from "../components/ui";
import CameraCapture from "./CameraCapture";
import { readPosition, type Position } from "./location";

/** Taking the photo should not take longer. Past this, the person may have left the outlet. */
const POSITION_LASTS_MS = 2 * 60_000;

type Step = "start" | "locating" | "camera" | "review";

/**
 * Location, then photo, then send. A failure goes back to the start for a fresh location, except
 * a face that did not match, which only needs another photo.
 */
export default function CheckIn({
  onDone,
}: {
  onDone: (faceMatched: boolean) => Promise<void>;
}) {
  const [step, setStep] = useState<Step>("start");
  const [position, setPosition] = useState<Position | null>(null);
  const [readAt, setReadAt] = useState(0);
  const [photo, setPhoto] = useState<Blob | null>(null);
  const [preview, setPreview] = useState("");
  const { busy, error, run } = useAction();

  useEffect(() => {
    if (!photo) return;
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  const locate = async () => {
    setStep("locating");
    const found = await run(async () => {
      setPosition(await readPosition());
      setReadAt(Date.now());
    });
    setStep(found ? "camera" : "start");
  };

  const send = async () => {
    if (!position || !photo) return;
    let retake = false;
    let faceMatched = false;
    const sent = await run(async () => {
      const age = Date.now() - readAt;
      // A clock set back gives a negative age, which proves nothing either.
      const fresh = age >= 0 && age <= POSITION_LASTS_MS;
      const here = fresh ? position : await readPosition();
      const form = new FormData();
      form.set("latitude", String(here.latitude));
      form.set("longitude", String(here.longitude));
      form.set("accuracy", String(here.accuracy));
      form.set("mocked", String(here.mocked));
      form.set("photo", photo, "check-in.jpg");
      try {
        const answer = await api<{ face_matched?: boolean }>("/me/attendance/check-in", {
          method: "POST",
          body: form,
        });
        faceMatched = answer.face_matched === true;
      } catch (failure) {
        retake = failure instanceof ApiError && failure.code === "FACE_NOT_MATCHED";
        throw failure;
      }
      await onDone(faceMatched);
    });
    if (!sent) setStep(retake ? "camera" : "start");
  };

  // The photo steps cover the screen, so the buttons are always in view.
  if (step === "camera" || step === "review") {
    return (
      <FullScreen label="Check-in photo" locked={busy} onClose={() => setStep("start")}>
        <Notice error={error} />
        {step === "camera" ? (
          <CameraCapture
            onTake={(taken) => {
              setPhoto(taken);
              setStep("review");
            }}
            onCancel={() => setStep("start")}
          />
        ) : (
          <>
            <img
              src={preview}
              alt="Your check-in photo"
              className="min-h-0 w-full flex-1 rounded-md bg-ink object-contain"
            />
            <div className="flex gap-3">
              <Button className="min-h-14 flex-1" disabled={busy} onClick={send}>
                {busy && <Waffle className="mr-2 inline-block size-6 bg-white align-middle" />}
                {busy ? "Checking in…" : "Send and check in"}
              </Button>
              <Button variant="plain" disabled={busy} onClick={() => setStep("camera")}>
                Retake
              </Button>
            </div>
          </>
        )}
      </FullScreen>
    );
  }

  return (
    <div className="space-y-3">
      <Notice error={error} />
      <Button className="min-h-14 w-full text-base!" disabled={step === "locating"} onClick={locate}>
        {step === "locating" && <Waffle className="mr-2 inline-block size-6 bg-white align-middle" />}
        {step === "locating" ? "Reading your location…" : "Check in"}
      </Button>
      <p className="text-sm text-muted">
        Your photo and location are recorded for attendance and deleted after 45 days.
      </p>
    </div>
  );
}
