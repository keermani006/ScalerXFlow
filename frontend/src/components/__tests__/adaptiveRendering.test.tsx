// @vitest-environment jsdom
import { afterEach, describe, it, expect } from 'vitest';
import { cleanup, render, screen, fireEvent } from '@testing-library/react';
import { AdaptiveResponseRenderer } from '../AdaptiveResponseRenderer/AdaptiveResponseRenderer';
import { MessageBubble } from '../MessageBubble/MessageBubble';
import type { Message } from '../../types/chat';

afterEach(() => cleanup());

describe('Adaptive Response Rendering — 9 Scenarios', () => {
  // Test 1 – Short conversational answer
  it('Test 1: renders short conversational answer as natural paragraphs without cards or tables', () => {
    const content =
      'An income certificate is an official document issued by the state revenue department. It certifies your annual family income for scholarships and welfare schemes.';
    const { container } = render(<AdaptiveResponseRenderer content={content} />);
    expect(screen.getByText(/official document issued by the state revenue department/i)).toBeTruthy();
    expect(container.querySelector('table')).toBeNull();
    expect(container.querySelector('article')).toBeNull();
  });

  // Test 2 – Long explanation with multiple sections
  it('Test 2: renders long explanation with clear headings and readable paragraphs', () => {
    const content = `## What Aadhaar is used for\n\nAadhaar serves as a unified identity and address proof across India.\n\n## Updating your address\n\nYou can update your address online through the UIDAI portal using a valid proof of address.`;
    const { container } = render(<AdaptiveResponseRenderer content={content} />);
    expect(screen.getByText('What Aadhaar is used for')).toBeTruthy();
    expect(screen.getByText('Updating your address')).toBeTruthy();
    expect(container.querySelector('table')).toBeNull();
  });

  // Test 3 – Government-service guide (including transforming oversized 3-column table!)
  it('Test 3: transforms oversized 3-column guide table into organized sections without losing evidence', () => {
    const tableGuide = `| Section | What the evidence says | Notes |
|---|---|---|
| **Where to apply** | Apply via the Tamil Nadu e-Sevai portal or visit your nearest e-Sevai centre in Tiruvallur. | [1] |
| **Documents required** | Carry Aadhaar card, Ration card, and a signed income self-declaration form. | Verified |
| **Fees and processing time** | Fee could not be confirmed from the retrieved sources. | Unverified |`;

    const { container } = render(
      <AdaptiveResponseRenderer
        content={tableGuide}
        service="income certificate"
        stateName="Tamil Nadu"
        district="Tiruvallur"
      />
    );

    // Oversized table MUST be transformed, not rendered as a <table>
    expect(container.querySelector('table')).toBeNull();
    expect(screen.getByText('Where to apply')).toBeTruthy();
    expect(screen.getByText(/Tamil Nadu e-Sevai portal/i)).toBeTruthy();
    expect(screen.getByText(/Fee could not be confirmed/i)).toBeTruthy();
    expect(screen.getByText(/Tiruvallur, Tamil Nadu/i)).toBeTruthy();
  });

  // Test 4 – Document checklist (8+ documents)
  it('Test 4: renders 8+ documents as an interactive checklist', () => {
    const docsGuide = `## Where to apply
Visit the Tahsildar office.

## Documents required
- Aadhaar card (original and photocopy)
- Ration card or smart family card
- Passport-size photographs (2 copies)
- Salary slip or employer income proof
- Bank passbook copy (last 6 months)
- Electricity or water bill for address proof
- Self-declaration form signed by applicant
- PAN card (if applicable)`;

    render(<AdaptiveResponseRenderer content={docsGuide} service="income certificate" />);
    expect(screen.getByText('Document readiness checklist')).toBeTruthy();
    expect(screen.getByText('0 of 8 ready')).toBeTruthy();
    const firstItem = screen.getByText(/Aadhaar card/i).closest('button');
    expect(firstItem).toBeTruthy();
    fireEvent.click(firstItem!);
    expect(screen.getByText('1 of 8 ready')).toBeTruthy();
  });

  // Test 5 – Application procedure (6+ steps)
  it('Test 5: renders 6+ steps as a numbered vertical timeline', () => {
    const stepsGuide = `## Where to apply
Apply online on the state portal.

## Application steps
1. Visit the official e-District portal.
2. Register with your mobile number and Aadhaar.
3. Select Income Certificate from Revenue Services.
4. Fill in personal and family income details.
5. Upload scanned copies of supporting documents.
6. Pay the application fee and save the acknowledgement number.`;

    const { container } = render(
      <AdaptiveResponseRenderer content={stepsGuide} service="income certificate" />
    );
    const ol = container.querySelector('ol');
    expect(ol).toBeTruthy();
    expect(ol!.querySelectorAll('li').length).toBe(6);
  });

  // Test 6 – Comparison table (short comparable attributes)
  it('Test 6: preserves short comparison tables cleanly inside ComparisonTable', () => {
    const comparison = `Here is a quick comparison of the two channels:

| Channel | Fee | Processing Time |
|---|---|---|
| Online e-District | Rs. 60 | 7 working days |
| CSC / e-Sevai | Rs. 60 + service charge | 7 working days |`;

    const { container } = render(<AdaptiveResponseRenderer content={comparison} />);
    const table = container.querySelector('table');
    expect(table).toBeTruthy();
    expect(screen.getByText('Online e-District')).toBeTruthy();
    expect(screen.getByText('Rs. 60')).toBeTruthy();
  });

  // Test 7 – Unverified information separated cleanly
  it('Test 7: renders unverified details in a restrained InformationNotice', () => {
    const guide = `## Where to apply
Apply at the Taluk office [1].

## Things to confirm before visiting
The exact fee could not be confirmed from the retrieved sources. Confirm office hours locally.`;

    render(<AdaptiveResponseRenderer content={guide} service="caste certificate" />);
    const notice = screen.getByRole('note');
    expect(notice).toBeTruthy();
    expect(notice.textContent).toMatch(/exact fee could not be confirmed/i);
  });

  // Test 8 – Source-heavy answer
  it('Test 8: renders multiple sources compactly with domain indicators', () => {
    const msg: Message = {
      id: 'm1',
      role: 'assistant',
      content: 'Apply through the state portal [1] or check status on e-District [2].',
      timestamp: Date.now(),
      sources: [
        { title: 'TNeGA Portal', url: 'https://www.tnesevai.tn.gov.in', official_domain: true, score: 0.95 },
        { title: 'TN e-District', url: 'https://tnedistrict.tn.gov.in', official_domain: true, score: 0.9 },
        { title: 'District Guide', url: 'https://example.com/guide', official_domain: false, score: 0.7 },
      ],
    };

    render(<MessageBubble message={msg} />);
    const toggle = screen.getByText('Sources (3)').closest('button');
    expect(toggle).toBeTruthy();
    fireEvent.click(toggle!);
    expect(screen.getByText('TNeGA Portal')).toBeTruthy();
    expect(screen.getByText('TN e-District')).toBeTruthy();
    expect(screen.getByText('District Guide')).toBeTruthy();
    expect(screen.getAllByText('Government domain indicator').length).toBe(2);
    expect(screen.getByText('Other domain — verify authority')).toBeTruthy();
  });

  // Test 9 – Long Markdown response with headings, lists, links, and table
  it('Test 9: renders long mixed Markdown response cleanly without crashing', () => {
    const longMd = `## Overview\n\nDriving licence renewal is handled by the RTO via [Parivahan Sewa](https://parivahan.gov.in).\n\n## Documents required\n\n- Existing driving licence\n- Form 1A medical certificate (if age 40+)\n- Address proof\n\n## Channel comparison\n\n| Mode | Portal | Visit needed |\n|---|---|---|\n| Online | Parivahan | Biometrics only |\n| Offline | Local RTO | Full visit |`;
    const { container } = render(<AdaptiveResponseRenderer content={longMd} service="driving licence renewal" />);
    expect(screen.getByText('Parivahan Sewa').getAttribute('href')).toBe('https://parivahan.gov.in');
    expect(container.querySelector('table')).toBeTruthy();
  });
});
