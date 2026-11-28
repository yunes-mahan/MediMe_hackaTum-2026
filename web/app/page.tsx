import Link from "next/link";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { buttonVariants } from "@/components/ui/button";
import { StartHere } from "@/components/videos/start-here";

const modes = [
  {
    href: "/tips",
    title: "Tips",
    description:
      "Short videos from colleagues and managers on how to do well in interviews, plus what to know about each company.",
    cta: "Watch tips",
  },
  {
    href: "/practice",
    title: "Practice",
    description:
      "Browse ranked questions by company, role, and project. Read, think, and prepare answers at your own pace. No microphone needed.",
    cta: "Start preparing",
  },
  {
    href: "/interview",
    title: "Live Interview",
    description:
      "Voice session with an AI interviewer. Imitates real interviewer styles, records your answers, scores you on content, structure, and delivery.",
    cta: "Start interview",
  },
  {
    href: "/progress",
    title: "Weak-spot Dashboard",
    description:
      "See which question types and interview phases you struggle with, based on the AI reports of your live interviews.",
    cta: "See your progress",
  },
];

const comingSoon = [
  {
    title: "Interactive Avatar",
    description:
      "Face-to-face video avatar on top of the voice session. In planning.",
  },
  {
    title: "Shared Interviewer Notes",
    description:
      "Rate interviewers and share tactical notes with other candidates.",
  },
];

export default function HomePage() {
  return (
    <div className="mx-auto max-w-6xl px-6 py-10">
      <section className="mb-10">
        <h1 className="text-3xl font-bold tracking-tight">
          Prepare for your next interview
        </h1>
        <p className="mt-2 max-w-2xl text-muted-foreground">
          Realistic practice built from real interview data — companies,
          roles, projects, and the questions interviewers actually ask.
        </p>
      </section>

      <StartHere />

      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {modes.map((mode) => (
          <Card key={mode.href} className="flex flex-col">
            <CardHeader>
              <CardTitle>{mode.title}</CardTitle>
              <CardDescription>{mode.description}</CardDescription>
            </CardHeader>
            <CardContent className="mt-auto">
              <Link href={mode.href} className={buttonVariants({ className: "w-full" })}>
                {mode.cta}
              </Link>
            </CardContent>
          </Card>
        ))}
      </section>

      <section className="mt-12">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Coming soon
        </h2>
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          {comingSoon.map((item) => (
            <Card key={item.title}>
              <CardHeader>
                <CardTitle className="text-base">{item.title}</CardTitle>
                <CardDescription className="text-xs">
                  {item.description}
                </CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
