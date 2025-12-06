#!/usr/bin/env node
/**
 * Test custom colors functionality
 */

// Simple syntax check for JavaScript
const fs = require('fs');
const path = require('path');

const jsFile = path.join(__dirname, 'static', 'unified-dashboard.js');
const cssFile = path.join(__dirname, 'static', 'unified-styles.css');
const htmlFile = path.join(__dirname, 'static', 'unified-dashboard.html');

console.log('[Test] Checking custom colors implementation...\n');

let passed = 0;
let failed = 0;

// Test 1: Check if customColors exists in JavaScript
const jsContent = fs.readFileSync(jsFile, 'utf-8');

if (jsContent.includes('customColors')) {
    console.log('[OK] customColors found in JavaScript');
    passed++;
} else {
    console.log('[FAIL] customColors NOT found in JavaScript');
    failed++;
}

// Test 2: Check if applyCustomColors function exists
if (jsContent.includes('function applyCustomColors')) {
    console.log('[OK] applyCustomColors() function found');
    passed++;
} else {
    console.log('[FAIL] applyCustomColors() function NOT found');
    failed++;
}

// Test 3: Check if resetCustomColors function exists
if (jsContent.includes('function resetCustomColors')) {
    console.log('[OK] resetCustomColors() function found');
    passed++;
} else {
    console.log('[FAIL] resetCustomColors() function NOT found');
    failed++;
}

// Test 4: Check if color picker HTML exists
const htmlContent = fs.readFileSync(htmlFile, 'utf-8');

if (htmlContent.includes('color-accent') && htmlContent.includes('color-keyword') && htmlContent.includes('color-turquoise')) {
    console.log('[OK] Color picker inputs found in HTML');
    passed++;
} else {
    console.log('[FAIL] Color picker inputs NOT found in HTML');
    failed++;
}

// Test 5: Check if CSS styling for color palette exists
const cssContent = fs.readFileSync(cssFile, 'utf-8');

if (cssContent.includes('.color-palette') && cssContent.includes('.color-input')) {
    console.log('[OK] Color palette CSS styling found');
    passed++;
} else {
    console.log('[FAIL] Color palette CSS styling NOT found');
    failed++;
}

// Test 6: Check if event handlers are setup
if (jsContent.includes("getElementById('settings-reset-all')")) {
    console.log('[OK] Reset all colors event handler found');
    passed++;
} else {
    console.log('[FAIL] Reset all colors event handler NOT found');
    failed++;
}

// Summary
console.log(`\n[Summary] ${passed} passed, ${failed} failed`);

if (failed === 0) {
    console.log('[SUCCESS] All implementation checks passed!');
    console.log('\nManual test instructions:');
    console.log('1. Open http://localhost:5051');
    console.log('2. Click Settings (gear icon)');
    console.log('3. Scroll down to "Custom Theme Colors"');
    console.log('4. Change a color and click "Save Settings"');
    console.log('5. Verify the color changes in the UI');
    console.log('6. Click reset button (↻) to reset to default');
    console.log('7. Click "Reset All Colors" to reset everything');
    process.exit(0);
} else {
    console.log('[FAILED] Some implementation checks failed!');
    process.exit(1);
}
