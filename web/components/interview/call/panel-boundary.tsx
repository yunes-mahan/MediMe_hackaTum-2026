"use client";

import { Component, type ReactNode } from "react";

/**
 * Keeps the call alive when an optional panel (captions, shared image) fails.
 * Without it, a render error there unmounts the call page and ends the interview.
 */
export class PanelBoundary extends Component<
  { name: string; fallback: ReactNode; children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: unknown) {
    console.error(`Call panel "${this.props.name}" failed:`, error);
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}
