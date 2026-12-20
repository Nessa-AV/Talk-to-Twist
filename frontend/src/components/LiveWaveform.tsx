"use client";

import { useEffect, useRef } from "react";

interface LiveWaveformProps {
  /** The live microphone stream from useAudioRecorder. */
  stream: MediaStream | null;
  /** How many bars are visible. */
  bars?: number;
}

/**
 * Scrolling volume bars driven by the real microphone signal:
 * an AnalyserNode measures loudness, and a new bar is added every ~50 ms.
 */
export function LiveWaveform({ stream, bars = 48 }: LiveWaveformProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !stream) return;
    const context = canvas.getContext("2d");
    if (!context) return;

    const AudioContextClass =
      window.AudioContext ??
      (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioContextClass) return;

    const audioContext = new AudioContextClass();
    void audioContext.resume();
    const source = audioContext.createMediaStreamSource(stream);
    const analyser = audioContext.createAnalyser();
    analyser.fftSize = 1024;
    source.connect(analyser); // not connected to the speakers, so no echo

    const samples = new Uint8Array(analyser.fftSize);
    const levels = new Array<number>(bars).fill(0);
    const color =
      getComputedStyle(canvas).getPropertyValue("--color-accent-strong").trim() || "#1f7a14";

    // Sharp drawing on high-DPI screens.
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    context.scale(dpr, dpr);

    const slot = width / bars;
    const barWidth = Math.max(2, slot * 0.55);
    context.strokeStyle = color;
    context.lineWidth = barWidth;
    context.lineCap = "round";

    let frame = 0;
    let windowPeak = 0;
    let lastPush = performance.now();

    const draw = (now: number) => {
      // Loudness of this moment (RMS of the raw waveform, 0..1).
      analyser.getByteTimeDomainData(samples);
      let sum = 0;
      for (const value of samples) {
        const centered = (value - 128) / 128;
        sum += centered * centered;
      }
      windowPeak = Math.max(windowPeak, Math.sqrt(sum / samples.length));

      // Every ~50 ms: add a bar and scroll. The square root boosts quiet speech.
      if (now - lastPush >= 50) {
        levels.push(Math.min(1, Math.sqrt(windowPeak) * 1.7));
        levels.shift();
        windowPeak = 0;
        lastPush = now;
      }

      context.clearRect(0, 0, width, height);
      const centerY = height / 2;
      levels.forEach((level, index) => {
        const barHeight = Math.max(barWidth + 1, level * height);
        const half = (barHeight - barWidth) / 2;
        const x = index * slot + slot / 2;
        context.globalAlpha = 0.3 + 0.7 * (index / (bars - 1)); // older bars fade
        context.beginPath();
        context.moveTo(x, centerY - half);
        context.lineTo(x, centerY + half);
        context.stroke();
      });
      context.globalAlpha = 1;

      frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);

    return () => {
      cancelAnimationFrame(frame);
      source.disconnect();
      void audioContext.close();
    };
  }, [stream, bars]);

  return <canvas ref={canvasRef} className="h-16 w-full" aria-hidden="true" />;
}