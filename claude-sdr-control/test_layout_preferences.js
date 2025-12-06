#!/usr/bin/env node
/**
 * Test layout preferences functionality
 */

// Simple syntax check for JavaScript
const fs = require('fs');
const path = require('path');

const jsFile = path.join(__dirname, 'static', 'unified-dashboard.js');
const cssFile = path.join(__dirname, 'static', 'unified-styles.css');
const htmlFile = path.join(__dirname, 'static', 'unified-dashboard.html');

console.log('[Test] Checking layout preferences implementation...\n');

let passed = 0;
let failed = 0;

// Test 1: Check if layout exists in JavaScript defaultSettings
const jsContent = fs.readFileSync(jsFile, 'utf-8');

if (jsContent.includes('layout:') && jsContent.includes('\'hidden\'')) {
    console.log('[OK] layout setting found in defaultSettings');
    passed++;
} else {
    console.log('[FAIL] layout setting NOT found in defaultSettings');
    failed++;
}

// Test 2: Check if applyLayout function exists
if (jsContent.includes('function applyLayout')) {
    console.log('[OK] applyLayout() function found');
    passed++;
} else {
    console.log('[FAIL] applyLayout() function NOT found');
    failed++;
}

// Test 3: Check if populateSidebar function exists
if (jsContent.includes('function populateSidebar')) {
    console.log('[OK] populateSidebar() function found');
    passed++;
} else {
    console.log('[FAIL] populateSidebar() function NOT found');
    failed++;
}

// Test 4: Check if layout dropdown exists in HTML
const htmlContent = fs.readFileSync(htmlFile, 'utf-8');

if (htmlContent.includes('setting-layout') && htmlContent.includes('Sidebar Position')) {
    console.log('[OK] Layout dropdown found in settings HTML');
    passed++;
} else {
    console.log('[FAIL] Layout dropdown NOT found in settings HTML');
    failed++;
}

// Test 5: Check if sidebar HTML structure exists
if (htmlContent.includes('class="sidebar"') && htmlContent.includes('id="sidebar"')) {
    console.log('[OK] Sidebar HTML structure found');
    passed++;
} else {
    console.log('[FAIL] Sidebar HTML structure NOT found');
    failed++;
}

// Test 6: Check if sidebar CSS exists
const cssContent = fs.readFileSync(cssFile, 'utf-8');

if (cssContent.includes('.sidebar') && cssContent.includes('layout-sidebar-left')) {
    console.log('[OK] Sidebar CSS styling found');
    passed++;
} else {
    console.log('[FAIL] Sidebar CSS styling NOT found');
    failed++;
}

// Test 7: Check if layout classes exist
if (cssContent.includes('layout-sidebar-hidden') &&
    cssContent.includes('layout-sidebar-right')) {
    console.log('[OK] Layout CSS classes found (hidden/left/right)');
    passed++;
} else {
    console.log('[FAIL] Layout CSS classes NOT found');
    failed++;
}

// Test 8: Check if sidebar close button handler exists
if (jsContent.includes('sidebar-close') && jsContent.includes('onclick')) {
    console.log('[OK] Sidebar close button handler found');
    passed++;
} else {
    console.log('[FAIL] Sidebar close button handler NOT found');
    failed++;
}

// Test 9: Check if layout is saved in saveSettings
if (jsContent.includes('layout: document.getElementById(\'setting-layout\').value')) {
    console.log('[OK] Layout saving in saveSettings found');
    passed++;
} else {
    console.log('[FAIL] Layout saving NOT found in saveSettings');
    failed++;
}

// Test 10: Check if layout is loaded in loadSettings
if (jsContent.includes('applyLayout(settings.layout)')) {
    console.log('[OK] Layout loading in loadSettings found');
    passed++;
} else {
    console.log('[FAIL] Layout loading NOT found in loadSettings');
    failed++;
}

// Summary
console.log(`\n[Summary] ${passed} passed, ${failed} failed`);

if (failed === 0) {
    console.log('[SUCCESS] All implementation checks passed!');
    console.log('\nManual test instructions:');
    console.log('1. Open http://localhost:5051');
    console.log('2. Click Settings (gear icon)');
    console.log('3. Find "Sidebar Position" dropdown');
    console.log('4. Select "Left Sidebar" and click "Save Settings"');
    console.log('5. Verify sidebar appears on left with apps, stats, and activity');
    console.log('6. Select "Right Sidebar" and verify sidebar moves to right');
    console.log('7. Click × button in sidebar to hide it');
    console.log('8. Reload page - settings should persist');
    process.exit(0);
} else {
    console.log('[FAILED] Some implementation checks failed!');
    process.exit(1);
}
