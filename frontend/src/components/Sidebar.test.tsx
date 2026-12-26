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
    expect(markup).toContain('aria-label="Issues - Issue Sentinel"');
    const issueButton = markup.match(/<button(?=[^>]*aria-label="Issues - Issue Sentinel")[^>]*>[\s\S]*?<\/button>/)?.[0];
    expect(issueButton).toBeDefined();
    expect(issueButton).toContain('min-w-0 flex-1');
    expect(issueButton).toContain('max-w-full truncate tracking-tight');
    expect(markup).toContain('Open more menu');
  });
});
