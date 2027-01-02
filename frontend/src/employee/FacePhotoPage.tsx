import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import type { FacePhoto } from "../api/types";
import FullScreen from "../components/FullScreen";
import { useAction, useLoad } from "../components/hooks";
import Loader, { Waffle } from "../components/Loader";
import { Button, buttonClass, CARD, Notice, PageTitle } from "../components/ui";
import CameraCapture from "./CameraCapture";
import EmployeeShell from "./EmployeeShell";
import { FACE_PHOTO_SENT } from "./useFacePhotoNeeded";

/** Raise this, and CONSENT_VERSION in the backend's face_photos.py, when the notice's meaning changes. */
const CONSENT_VERSION = 1;

const NOTICE = [
  "Your check-in photos will be compared with this photo to confirm that it is you.",
  "Amazon Web Services, a cloud company, will do the comparison, so both photos will be sent to it.",
  "Only you and Wafflesome's admins can see this photo in the app.",
  "It is deleted when it is replaced or when you leave. Check-in photos are deleted after 45 days.",
  "A computer can be wrong. An admin checks the photos before anything is decided.",
  "You can change your mind: ask your admin to delete this photo.",
];

export default function FacePhotoPage() {
  return (
    <EmployeeShell>
      <PageTitle>Face photo</PageTitle>
      <FaceCard />
    </EmployeeShell>
  );
}

function FaceCard() {
  const { data, error, reload } = useLoad<FacePhoto>("/me/face-photo");
  const [replacing, setReplacing] = useState(false);

  if (error) return <Notice error={error} />;
  if (!data) return <Loader />;

  const sent = data.status === "pending" || data.status === "approved";
  return (
    <section className={`${CARD} max-w-xl space-y-4`}>
      {data.status === "rejected" && !replacing && (
        <p className="rounded-md bg-tint p-3">
          Your admin asked for a new photo.{data.admin_note && ` Reason: ${data.admin_note}`}
        </p>
      )}
      {sent && !replacing ? (
        <>
          {data.photo_url && (
            <img src={data.photo_url} alt="Your face photo" className="w-full rounded-md bg-tint" />
          )}
          {data.status === "approved" ? (
            <p>Approved. To change it, ask your admin.</p>
          ) : (
            <>
              <p>Sent. Waiting for an admin to approve it.</p>
              <Button variant="plain" onClick={() => setReplacing(true)}>
                Take it again
              </Button>
            </>
          )}
          <Link to="/" className={`${buttonClass()} w-full`}>
            Go to Today
          </Link>
        </>
      ) : (
        <TakeFacePhoto
          onSent={async () => {
            await reload();
            setReplacing(false);
            window.dispatchEvent(new Event(FACE_PHOTO_SENT));
          }}
        />
      )}
    </section>
  );
}

/** The notice, then a live photo, then send. There is no way to choose a saved picture. */
function TakeFacePhoto({ onSent }: { onSent: () => Promise<void> }) {
  const [agreed, setAgreed] = useState(false);
  const [step, setStep] = useState<"notice" | "camera" | "review">("notice");
  const [photo, setPhoto] = useState<Blob | null>(null);
  const [preview, setPreview] = useState("");
  const { busy, error, run } = useAction();

  useEffect(() => {
    if (!photo) return;
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  const send = () =>
    void run(async () => {
      if (!photo) return;
      const form = new FormData();
      form.set("consent_version", String(CONSENT_VERSION));
      form.set("photo", photo, "face.jpg");
      await api("/me/face-photo", { method: "PUT", body: form });
      await onSent();
    });

  // The photo steps cover the screen, so the buttons are always in view.
  if (step !== "notice") {
    return (
      <FullScreen label="Face photo" locked={busy} onClose={() => setStep("notice")}>
        {step === "camera" ? (
          <>
            <p>Look straight at the camera in good light. Take off any cap, mask or dark glasses.</p>
            <CameraCapture
              onTake={(taken) => {
                setPhoto(taken);
                setStep("review");
              }}
              onCancel={() => setStep("notice")}
            />
          </>
        ) : (
          <>
            <p>Is your whole face clear, with nobody else in the photo?</p>
            <Notice error={error} />
            <img
              src={preview}
              alt="The face photo you just took"
              className="min-h-0 w-full flex-1 rounded-md bg-ink object-contain"
            />
            <div className="flex gap-3">
              <Button className="min-h-14 flex-1" disabled={busy} onClick={send}>
                {busy && <Waffle className="mr-2 inline-block size-6 bg-white align-middle" />}
                {busy ? "Sending…" : "Send to admin"}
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
    <>
      <h2 className="text-lg font-bold">Your admin needs a photo of your face</h2>
      <p>
        It is used to check that it is you when you check in. You need to send it before you can use
        the app. If you do not agree, speak to your admin. Please read this first:
      </p>
      <ul className="list-disc space-y-2 pl-5">
        {NOTICE.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <label className="flex min-h-11 items-center gap-3 font-semibold">
        <input
          type="checkbox"
          className="size-5 shrink-0"
          checked={agreed}
          onChange={(event) => setAgreed(event.target.checked)}
        />
        I agree to my photos being used this way
      </label>
      <Button className="w-full" disabled={!agreed} onClick={() => setStep("camera")}>
        Open camera
      </Button>
    </>
  );
}
