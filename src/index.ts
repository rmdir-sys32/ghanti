import { speak } from "./sarvam.js";

const audio = await speak("Ghanti is awake.");
console.log(`Received ${audio.length} chars of base64 audio from Sarvam Bulbul.`);
