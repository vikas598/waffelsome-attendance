// Only in the Android app. The website's build leaves this file out.

import { App } from "@capacitor/app";
import { Directory, Encoding, Filesystem } from "@capacitor/filesystem";
import { Share } from "@capacitor/share";

/** The phone's Back button closes an open sheet, then goes back, then leaves the app. */
export async function handleBackButton(): Promise<void> {
  await App.addListener("backButton", ({ canGoBack }) => {
    const sheet = document.querySelector<HTMLDialogElement>("dialog[open]");
    if (sheet) sheet.close();
    else if (canGoBack) window.history.back();
    else void App.minimizeApp();
  });
}

/** An app has no downloads folder of its own, so the person picks where the file goes. */
export async function shareTextFile(text: string, filename: string): Promise<void> {
  const { uri } = await Filesystem.writeFile({
    path: filename,
    data: text,
    directory: Directory.Cache,
    encoding: Encoding.UTF8,
  });
  try {
    await Share.share({ title: filename, files: [uri] });
  } catch (error) {
    // Closing the share sheet is a choice, not a failure.
    if (!/cancel/i.test((error as Error).message)) throw error;
  }
}
