/** Three visible rules, aligned with accounts.validators.PasswordComplexityValidator. */
export function passwordRules(password: string) {
  const hasLetters = /\p{L}/u.test(password);
  const hasNumbers = /\p{Nd}/u.test(password);
  const mixedCase = /\p{Ll}/u.test(password) && /\p{Lu}/u.test(password);
  // Unicode punctuation plus ASCII punctuation/symbols, including !, $, +.
  // Whitespace and emoji do not satisfy the punctuation requirement.
  const punctuation = /[\p{P}\x21-\x2f\x3a-\x40\x5b-\x60\x7b-\x7e]/u.test(password);

  return [
    { id: 'length', label: 'At least 8 characters', met: [...password].length >= 8 },
    { id: 'alphanumeric', label: 'Includes letters and numbers', met: hasLetters && hasNumbers },
    { id: 'variation', label: 'Uppercase and lowercase letters, or punctuation', met: mixedCase || punctuation }
  ];
}
