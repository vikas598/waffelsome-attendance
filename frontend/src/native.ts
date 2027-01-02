// Only in the Android app. The website's build leaves this file out.

import { App } from "@capacitor/app";
import { registerPlugin, type PluginListenerHandle } from "@capacitor/core";
import { Directory, Encoding, Filesystem } from "@capacitor/filesystem";
import { Share } from "@capacitor/share";

type Reading = { latitude: number; longitude: number; accuracy: number; mocked: boolean };

/** android/app/src/main/java/com/wafflesome/attendance/DeviceLocationPlugin.java */
const DeviceLocation = registerPlugin<{
  start(): Promise<void>;
  stop(): Promise<void>;
  addListener(name: "reading", listener: (reading: Reading) => void): Promise<PluginListenerHandle>;
}>("DeviceLocation");

/** Sends readings until the returned function is called. A failure gives its code. */
export async function watchLocation(
  onReading: (reading: Reading) => void,
  onFailure: (code: string) => void,
): Promise<() => Promise<void>> {
  const listener = await DeviceLocation.addListener("reading", onReading);
  // Not awaited: the answer comes only after the person has dealt with the permission question.
  DeviceLocation.start().catch((error: { code?: string }) => onFailure(error.code ?? ""));
  return async () => {
    await listener.remove();
    await DeviceLocation.stop();
  };
}

/** The phone's Back button closes an open sheet or list, then goes back, then leaves the app. */
export async function handleBackButton(): Promise<void> {
  await App.addListener("backButton", ({ canGoBack }) => {
    const sheet = document.querySelector<HTMLDialogElement>("dialog[open]");
    const list = document.querySelector<HTMLElement>("[aria-haspopup=listbox][aria-expanded=true]");
    if (sheet) sheet.close();
    else if (list) list.click();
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
