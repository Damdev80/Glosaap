"use client";

import React from "react";

interface ShinyTextProps {
  text: string;
  className?: string;
}

export function ShinyText({ text, className = "" }: ShinyTextProps) {
  return (
    <span className={`inline-block font-bold text-[#188DCC] ${className}`}>
      {text}
    </span>
  );
}
