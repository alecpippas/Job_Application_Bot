import { ApiError, formatValidationDetails } from "../api/client";

export function ErrorDisplay({ error }: { error: unknown }) {
  if (error instanceof ApiError) {
    const extra = formatValidationDetails(error.details);
    return (
      <div className="error" role="alert">
        <strong>{error.code}</strong>: {error.message}
        {extra ? `\n${extra}` : ""}
      </div>
    );
  }
  if (error instanceof Error) {
    return (
      <div className="error" role="alert">
        {error.message}
      </div>
    );
  }
  return (
    <div className="error" role="alert">
      Unknown error
    </div>
  );
}
