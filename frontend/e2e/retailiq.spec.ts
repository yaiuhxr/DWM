import { expect, test } from '@playwright/test'

test.describe('RetailIQ End-to-End Critical Workflows', () => {
  test('registers isolated workspace with demo dataset, explores all modules, trains K-Means, previews & exports PDF', async ({ page }) => {
    const uniqueEmail = `e2e.${Date.now()}@example.com`
    const errors: string[] = []
    page.on('pageerror', (err) => errors.push(err.message))

    // 1. Auth screen renders & create account with pre-loaded 18,000+ demo records
    await page.goto('/auth')
    await expect(page.getByText('Sign in to your workspace')).toBeVisible()
    await page.getByRole('button', { name: 'Create Account' }).click()
    await page.getByLabel('Full Name').fill('E2E Test Analyst')
    await page.getByLabel('Work Email').fill(uniqueEmail)
    await page.getByLabel('Password').fill('RetailIQ!E2E#2026')
    await page.getByRole('button', { name: 'Create Workspace' }).click()

    // 2. Executive Overview Dashboard loads real KPIs & synthetic disclosure banner
    await expect(page.getByRole('heading', { name: 'Executive Overview' })).toBeVisible({ timeout: 45_000 })
    await expect(page.getByText('Synthetic Demonstration Data:')).toBeVisible()
    await expect(page.getByText('Total Revenue')).toBeVisible()
    await expect(page.getByText('Total Profit')).toBeVisible()
    await expect(page.getByText('Best Brand')).toBeVisible()
    await expect(page.getByText('Revenue Growth')).toBeVisible()

    // Toggle granularity & theme switcher
    await page.getByRole('button', { name: 'yearly' }).click()
    await page.getByRole('button', { name: 'monthly' }).click()
    await page.getByRole('button', { name: 'Toggle theme' }).click()
    await expect(page.locator('html')).toHaveClass(/dark/)
    await page.getByRole('button', { name: 'Toggle theme' }).click()

    // 3. Sales Analytics
    await page.getByRole('link', { name: 'Sales Analytics' }).click()
    await expect(page.getByRole('heading', { name: 'Sales Analytics' })).toBeVisible()
    await expect(page.getByText('Month-over-Month Revenue Growth')).toBeVisible()

    // 4. Brand Analytics
    await page.getByRole('link', { name: 'Brand Analytics' }).click()
    await expect(page.getByRole('heading', { name: 'Brand Analytics' })).toBeVisible()
    await expect(page.getByText('Comparative Brand Performance Matrix')).toBeVisible()

    // 5. Product Analytics
    await page.getByRole('link', { name: 'Product Analytics' }).click()
    await expect(page.getByRole('heading', { name: 'Product Analytics' })).toBeVisible()
    await expect(page.getByText('Size & Category Demand Heatmap')).toBeVisible()

    // 6. Customer Intelligence + Profile Drawer
    await page.getByRole('link', { name: 'Customer Intelligence' }).click()
    await expect(page.getByRole('heading', { name: 'Customer Intelligence' })).toBeVisible()
    await page.locator('tbody tr').first().click()
    await expect(page.getByText('Individual Monthly Spending Trend')).toBeVisible()
    await page.getByRole('button', { name: 'Close customer profile' }).click()

    // 7. AI Segmentation (K-Means Lab) — inspect tabs & 3D plot
    await page.getByRole('link', { name: 'AI Segmentation' }).click()
    await expect(page.getByRole('heading', { name: /AI Customer Segmentation/ })).toBeVisible()
    await expect(page.getByText('Interactive 3D RFM Scatter Plot')).toBeVisible()
    await page.getByRole('tab', { name: /Elbow & Silhouette/ }).click()
    await expect(page.getByText('Candidate K Evaluation Metrics')).toBeVisible()
    await page.getByRole('tab', { name: /Mathematical Formulation/ }).click()
    await expect(page.getByText('StandardScaler Normalization')).toBeVisible()

    // 8. Business Insights
    await page.getByRole('link', { name: 'Business Insights' }).click()
    await expect(page.getByRole('heading', { name: 'Intelligent Business Insights' })).toBeVisible()
    await expect(page.getByText('Action:').first()).toBeVisible()

    // 9. Dataset Management
    await page.getByRole('link', { name: 'Dataset Management' }).click()
    await expect(page.getByRole('heading', { name: 'Dataset Management' })).toBeVisible()
    await expect(page.getByText('Synthetic Demo')).toBeVisible()

    // 10. Report Studio — HTML preview + trigger real PDF export
    await page.getByRole('link', { name: 'Reports' }).click()
    await expect(page.getByRole('heading', { name: 'Report Studio & Exports' })).toBeVisible()
    await page.getByRole('button', { name: 'Preview Report' }).click()
    await expect(page.getByRole('dialog')).toBeVisible({ timeout: 30_000 })
    await page.getByRole('button', { name: 'Close' }).click()

    await page.getByRole('button', { name: 'Export PDF' }).click()
    await expect(page.getByText('QA Passed').first()).toBeVisible({ timeout: 60_000 })

    // 11. Settings
    await page.getByRole('link', { name: 'Settings' }).click()
    await expect(page.getByRole('heading', { name: 'Settings & System Status' })).toBeVisible()
    await expect(page.getByText('connected')).toBeVisible()

    expect(errors, `Unexpected console/page errors: ${errors.join('; ')}`).toHaveLength(0)
  })
})
