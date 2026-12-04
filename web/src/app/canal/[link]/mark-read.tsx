"use client";

import { useEffect } from "react";
import { markChannelRead } from "../actions";

/** Abrir a conversa marca as respostas como lidas; a equipe passa a ver «lida pelo cliente». */
export function MarkRead({ link, unread }: { link: string; unread: boolean }) {
  useEffect(() => {
    if (unread) void markChannelRead(link);
  }, [link, unread]);
  return null;
}
