// Fictional bank rules, written for this demo. Each line of business is a rulebook; the code is shared.
// `reviewer` is the role that may open the restricted rules and sign off provisional answers.
const topic = (t) => ({ ...t, notice: { [t.asker]: t.rules.some((r) => !r.readers.includes(t.asker)), [t.reviewer]: false } });
const L = ['rm', 'credit'], W = ['adviser', 'control'], C = ['branch', 'payments'];
export const topics = [
  topic({ topic: 'loan_extension', version: 3, business: 'Commercial banking', title: 'Can I extend this commercial property loan by 12 months?', asker: 'rm', reviewer: 'credit', rules: [
    { id: 'L1', readers: L, then: 'allow', beats: [], when: [['ltv', 'atMost', 65]], text: 'A loan at or below 65% of the property’s value may be extended by 12 months.' },
    { id: 'L2', readers: L, then: 'deny', beats: [], when: [['ltv', 'over', 65]], text: 'A loan above 65% of the property’s value may not be extended.' },
    { id: 'L3', readers: L, then: 'allow', beats: ['L2'], when: [['ltv', 'over', 65], ['ltv', 'atMost', 75], ['cover', 'atLeast', 1.25]], text: 'Exception: up to 75% is acceptable if income covers debt payments at least 1.25 times.' },
    { id: 'L4', readers: L, then: 'deny', beats: ['L1', 'L3'], when: [['missed', 'is', true]], text: 'Exception: no extension if a payment was missed in the last 12 months.' },
    { id: 'L5', readers: L, then: 'cancel', beats: ['L4'], when: [['missed', 'is', true], ['cured', 'is', true]], text: 'Exception: a missed payment that was made good within 30 days does not count.' },
    { id: 'L6', readers: L, then: 'deny', beats: ['L1', 'L3'], when: [['floodZone', 'is', true], ['insured', 'is', false]], text: 'Climate: no extension on a building in a high-risk flood zone unless flood insurance is in place.' },
    { id: 'L7', readers: ['credit'], then: 'deny', beats: ['L1', 'L3'], when: [['atCap', 'is', true]], text: 'Restricted: no extension while the borrower group is at its internal exposure limit. The limit is not disclosed outside credit risk.' },
  ] }),
  topic({ topic: 'recommendation', version: 7, business: 'Wealth management', title: 'Can I recommend this security to my client?', asker: 'adviser', reviewer: 'control', rules: [
    { id: 'W1', readers: W, then: 'allow', beats: [], when: [['approved', 'is', true]], text: 'A security on the approved product list may be recommended.' },
    { id: 'W2', readers: W, then: 'deny', beats: [], when: [['approved', 'is', false]], text: 'A security that is not on the approved product list may not be recommended.' },
    { id: 'W3', readers: W, then: 'deny', beats: ['W1'], when: [['tooRisky', 'is', true]], text: 'Exception: not if it is riskier than the client’s profile.' },
    { id: 'W4', readers: W, then: 'cancel', beats: ['W3'], when: [['tooRisky', 'is', true], ['share', 'atMost', 5]], text: 'Exception: a holding of up to 5% of the portfolio may be riskier than the profile.' },
    { id: 'W5', readers: ['control'], then: 'deny', beats: ['W1'], when: [['restricted', 'is', true]], text: 'Restricted: no recommendations in a security on the confidential list. The list is not disclosed outside the control room.' },
  ] }),
  topic({ topic: 'payment_release', version: 1, business: 'Consumer banking', title: 'Can I release this payment?', asker: 'branch', reviewer: 'payments', rules: [
    { id: 'P1', readers: C, then: 'allow', beats: [], when: [['changed', 'is', false]], text: 'A payment to unchanged bank details may be released.' },
    { id: 'P2', readers: C, then: 'deny', beats: [], when: [['changed', 'is', true]], text: 'A payment to changed bank details must be held.' },
    { id: 'P3', readers: C, then: 'allow', beats: ['P2'], when: [['changed', 'is', true], ['calledBack', 'is', true]], text: 'Exception: it may be released once the client has confirmed the change on a call to a known number.' },
    { id: 'P4', readers: C, then: 'deny', beats: ['P3'], when: [['changed', 'is', true], ['amount', 'over', 50000]], text: 'Exception: above $50,000 a call alone is not enough and the payment stays on hold.' },
  ] }),
];

// What each fact means, in words a person or a model can fill in.
export const facts = {
  ltv: ['number', 'Loan as % of property value'], cover: ['number', 'Income ÷ debt payments'],
  missed: ['yes/no', 'Missed a payment in the last 12 months'], cured: ['yes/no', 'Missed payment was made good within 30 days'],
  floodZone: ['yes/no', 'Building is in a high-risk flood zone'], insured: ['yes/no', 'Flood insurance is in place'],
  atCap: ['yes/no', 'Borrower group is at its exposure limit'],
  approved: ['yes/no', 'On the approved product list'], tooRisky: ['yes/no', 'Riskier than the client’s profile'], share: ['number', 'Share of portfolio (%)'], restricted: ['yes/no', 'On the confidential list'],
  changed: ['yes/no', 'Bank details were changed'], calledBack: ['yes/no', 'Client confirmed on a call'], amount: ['number', 'Amount ($)'],
};
