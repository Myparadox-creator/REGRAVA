import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import { Sidebar } from './Sidebar';

describe('Sidebar mobile navigation', () => {
  it('exposes Issue Sentinel while keeping navigation items shrinkable on narrow screens', () => {
    const markup = renderToStaticMarkup(
      <Sidebar
        currentTab="overview"
        onTabChange={() => {}}
        openFindingsCount={0}
        githubAccount={null}
        user={null}
      />
    );

    expect(markup).toContain('aria-label="Mobile Navigation"');
    expect(markup).toContain('aria-label="Issue Sentinel"');
    expect(markup).toContain('>Issues</span>');
    expect(markup).toContain('min-w-0 flex-1');
    expect(markup).toContain('Open more menu');
  });
});
