import { Component, type ReactNode } from "react";
import { Button } from "./Button";

interface ErrorBoundaryState {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<
  { children: ReactNode },
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error.message || "An unexpected UI rendering error occurred.",
    };
  }

  render() {
    if (this.state.hasError) {
      return (
        <main className="min-h-screen bg-background text-on-background flex items-center justify-center p-xl">
          <div className="max-w-md w-full bg-surface border border-outline rounded p-xl flex flex-col gap-md text-center">
            <span
              className="material-symbols-outlined text-[40px] text-error mx-auto"
              aria-hidden="true"
            >
              error
            </span>
            <h1 className="font-headline text-headline-lg text-on-surface">
              Something went wrong
            </h1>
            <p className="font-body text-body-md text-on-surface-variant">
              {this.state.message}
            </p>
            <div className="flex justify-center pt-sm">
              <Button
                icon="refresh"
                onClick={() => {
                  this.setState({ hasError: false, message: "" });
                  window.location.assign("/events");
                }}
              >
                Return to Events
              </Button>
            </div>
          </div>
        </main>
      );
    }
    return this.props.children;
  }
}
