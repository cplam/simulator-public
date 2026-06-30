import { test, expect } from '@playwright/test';

const API_BASE = 'http://localhost:5173/api';

// Simple mock data
const agents = [
  { user_id: 1, name: 'Alice', age: 25, action_state: 'idle' },
  { user_id: 2, name: 'Bob', age: 28, action_state: 'walking' },
  { user_id: 3, name: 'Charlie', age: 30, action_state: 'working' },
];

function json(data: any, status = 200) {
  return {
    status,
    contentType: 'application/json',
    body: JSON.stringify(data),
  };
}

test.describe('Agent Info from Agents List', () => {
  test.beforeEach(async ({ page }) => {
    // Intercept backend API calls and provide mock data
    await page.route('**/api/agent/**', async (route) => {
      const url = route.request().url();

      // List agents
      if (url.endsWith('/api/agent/') || url.endsWith('/api/agent')) {
        return route.fulfill(
          json({ data: agents })
        );
      }

      // Batch fields
      if (url.includes('/api/agent/batch')) {
        // Extract id
        const match = url.match(/ids=(\d+)/);
        const id = match ? Number(match[1]) : 1;
        return route.fulfill(
          json({
            data: {
              agents: [
                {
                  id,
                  fields: {
                    personality: ['kind', 'curious'],
                    identity: `Agent ${id}`,
                    hobbies: ['reading'],
                    habits: ['jogging'],
                    goals: ['help people'],
                    current_position: [10, 20],
                    current_venue: { area: 'Park', facility: 'Playground' },
                    relationships: [],
                    memory_stream: [],
                  },
                },
              ],
            },
          })
        );
      }

      // Single field
      const fieldMatch = url.match(/\/api\/agent\/(\d+)\/(\w+)/);
      if (fieldMatch) {
        const [, idStr, field] = fieldMatch;
        const id = Number(idStr);
        const map: Record<string, any> = {
          identity: `Agent ${id}`,
          personality: ['kind'],
          hobbies: ['reading'],
          habits: ['jogging'],
          goals: ['help people'],
          current_position: [10, 20],
          current_venue: { area: 'Park', facility: 'Playground' },
        };
        return route.fulfill(json({ data: { value: map[field] ?? null } }));
      }

      // Single profile
      const singleMatch = url.match(/\/api\/agent\/(\d+)$/);
      if (singleMatch) {
        const id = Number(singleMatch[1]);
        return route.fulfill(
          json({
            data: {
              id,
              name: `Agent ${id}`,
              personality: ['kind', 'curious'],
              identity: `Agent ${id}`,
              hobbies: ['reading'],
              habits: ['jogging'],
              goals: ['help people'],
              current_position: [10, 20],
              current_venue: { area: 'Park', facility: 'Playground' },
              relationships: [],
              memory_stream: [],
            },
          })
        );
      }

      // Default fallthrough
      return route.fulfill(json({ data: {} }, 404));
    });
  });

  test('opens Agents list, selects an agent, shows Agent Info (no black screen)', async ({ page }) => {
    await page.goto('http://localhost:5173/');

    // Open agents list
    await page.getByRole('button', { name: 'Open agents list' }).click();

    // Wait for one of mocked agent cards to appear
    await expect(page.getByText('Alice').first()).toBeVisible();

    // Click the agent card
    await page.getByText('Alice').first().click();

    // Agents list should close (search input disappears)
    await expect(page.getByPlaceholder('Search agent...')).toBeHidden();

    // Agent info window should appear with tabs visible and enabled
    await expect(page.getByRole('button', { name: 'Information' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Plan' })).toBeEnabled();
    await expect(page.getByRole('button', { name: 'Memory Stream' })).toBeVisible();

    //wait 2 seconds to ensure no black screen appears  
    await page.waitForTimeout(2000);
  });
});
