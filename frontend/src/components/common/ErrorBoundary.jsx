import React from 'react';
import { AlertTriangle } from 'lucide-react';
import { Button, Card } from '../ui/Primitives';

export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-canvas p-6">
          <Card className="max-w-md w-full p-8 text-center">
            <AlertTriangle className="w-10 h-10 text-danger mx-auto mb-3" />
            <h2 className="text-lg font-semibold text-navy">Application Error</h2>
            <p className="text-sm text-textSecondary mt-1">
              An unexpected interface error occurred. Reload the page to continue.
            </p>
            <Button className="mt-5" onClick={() => window.location.reload()}>
              Reload Page
            </Button>
          </Card>
        </div>
      );
    }
    return this.props.children;
  }
}
