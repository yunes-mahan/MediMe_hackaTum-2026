import type { CodeLanguage } from "@/lib/api";
import { CodeBlock } from "@/components/questions/code-block";
import { QuestionImage } from "@/components/questions/question-image";

type Props = {
  imageId: string | null;
  imageDescription?: string | null;
  code: string | null;
  codeLanguage: CodeLanguage | null;
  className?: string;
};

/** What a question shows the candidate: its image and/or code, stacked. */
export function QuestionMaterial({ imageId, imageDescription = null, code, codeLanguage, className }: Props) {
  if (!imageId && !code) return null;
  return (
    <div className={className}>
      <div className="space-y-3">
        {imageId && <QuestionImage imageId={imageId} description={imageDescription} className="max-h-80" />}
        {code && <CodeBlock code={code} language={codeLanguage} />}
      </div>
    </div>
  );
}
