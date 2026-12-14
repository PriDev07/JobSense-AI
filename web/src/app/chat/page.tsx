import type { Metadata } from "next";
import { ChatScreen } from "@/features/chat/chat-screen";

export const metadata: Metadata = {
  title: "Chat",
  description: "A job search assistant that shows its tool calls and remembers your preferences.",
};

export default function ChatPage() {
  return <ChatScreen />;
}
