import type { SystemStatus } from '../../api/types'
import { LandingCta } from './LandingCta'
import { LandingFaq } from './LandingFaq'
import { LandingFeatures } from './LandingFeatures'
import { LandingFooter } from './LandingFooter'
import { LandingHero } from './LandingHero'
import { LandingNav } from './LandingNav'
import { LandingProblemSolution } from './LandingProblemSolution'
import { LandingStatus } from './LandingStatus'
import { LandingWorkflow } from './LandingWorkflow'

export function LandingPage({ system }: { system: SystemStatus }) {
  return (
    <div className="lp-root">
      <LandingHero />
      <LandingNav online />
      <main className="lp-main">
        <LandingProblemSolution />
        <LandingWorkflow />
        <LandingFeatures />
        <LandingStatus system={system} />
        <div className="lp-bottom-grid">
          <LandingFaq />
          <LandingCta />
        </div>
      </main>
      <LandingFooter />
    </div>
  )
}
