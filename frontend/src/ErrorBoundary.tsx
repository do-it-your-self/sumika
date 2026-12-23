import { Component, type ReactNode } from "react";

interface ErrorBoundaryProps {
  /** 例外が起きたときに、代わりに出すもの */
  fallback: ReactNode;
  children: ReactNode;
}

/** 中の部品で例外が起きても画面を真っ白にせず、fallback を出す。 */
export class ErrorBoundary extends Component<
  ErrorBoundaryProps,
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) return this.props.fallback;
    return this.props.children;
  }
}
