import { lazy, Suspense } from "react";
import { LazyMotion, MotionConfig, domAnimation } from "framer-motion";
import { Route, Switch, useLocation } from "wouter";
import ErrorBoundary from "./components/ErrorBoundary";
import { ThemeProvider } from "./contexts/ThemeContext";
import AgeGate from "./components/AgeGate";
import Analytics from "./components/Analytics";
import CursorGlow from "./components/CursorGlow";
import ScrollToTop from "./components/ScrollToTop";
import { isAgeGateExempt, normalizePathname } from "./lib/routes";

const Home = lazy(() => import("./pages/Home"));
const Services = lazy(() => import("./pages/Services"));
const Gallery = lazy(() => import("./pages/Gallery"));
const FAQ = lazy(() => import("./pages/FAQ"));
const Connect = lazy(() => import("./pages/Connect"));
const Checkout = lazy(() => import("./pages/Checkout"));
const CustomOrder = lazy(() => import("./pages/CustomOrder"));
const Events = lazy(() => import("./pages/Events"));
const Legal = lazy(() => import("./pages/Legal"));
const NotFound = lazy(() => import("./pages/NotFound"));
// Content editor for the iPhone app; renders NotFound on the public website.
const Admin = lazy(() => import("./pages/Admin"));

// Full-screen black fallback: invisible against the site's black background,
// so route chunks load without a visible flash.
function RouteFallback() {
  return <div className="min-h-screen bg-black" aria-busy="true" />;
}

function Router({ location }: { location: string }) {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Switch location={normalizePathname(location)}>
        <Route path={"/"} component={Home} />
        <Route path={"/services"} component={Services} />
        <Route path={"/gallery"} component={Gallery} />
        <Route path={"/faq"} component={FAQ} />
        <Route path={"/connect"} component={Connect} />
        <Route path={"/checkout/:serviceId"} component={Checkout} />
        <Route path={"/custom-order"} component={CustomOrder} />
        <Route path={"/events"} component={Events} />
        <Route path={"/admin"} component={Admin} />
        <Route path={"/privacy"}>{() => <Legal doc="privacy" />}</Route>
        <Route path={"/terms"}>{() => <Legal doc="terms" />}</Route>
        <Route path={"/2257"}>{() => <Legal doc="compliance" />}</Route>
        <Route path={"/404"} component={NotFound} />
        {/* Final fallback route */}
        <Route component={NotFound} />
      </Switch>
    </Suspense>
  );
}

function AppContent() {
  const [location] = useLocation();
  const bypassAgeGate = isAgeGateExempt(location);

  return (
    <>
      <ScrollToTop />
      <CursorGlow />
      <AgeGate bypass={bypassAgeGate} afterVerified={<Analytics />}>
        <Router location={location} />
      </AgeGate>
    </>
  );
}

function App() {
  return (
    <ErrorBoundary>
      <ThemeProvider
        defaultTheme="dark"
      >
        <LazyMotion features={domAnimation} strict>
          <MotionConfig reducedMotion="user">
            <AppContent />
          </MotionConfig>
        </LazyMotion>
      </ThemeProvider>
    </ErrorBoundary>
  );
}

export default App;
