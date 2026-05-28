/**
 * Infinx HR Analyzer — Core Frontend JavaScript
 * Handles interactive file uploads, progress stage animations, result filtering/sorting,
 * SVG score visualization, and past jobs CRUD operations.
 */

// Global state variables
let allCandidates = [];
let filteredCandidates = [];
let currentFilter = 'all';
let currentSort = 'score';
let jobIdToDelete = null;

// ============================================================================
// INDEX PAGE & FILE UPLOAD MANAGEMENT
// ============================================================================

function setupIndexPage() {
  const jdDropZone = document.getElementById('jdDropZone');
  const jdFileInput = document.getElementById('jdFile');
  const jdFileName = document.getElementById('jdFileName');
  
  const resumeDropZone = document.getElementById('resumeDropZone');
  const resumeFileInput = document.getElementById('resumeFiles');
  const resumeFileList = document.getElementById('resumeFileList');
  const resumeCountBadge = document.getElementById('resumeCount');
  
  const analyzeForm = document.getElementById('analyzeForm');
  const errorToast = document.getElementById('errorToast');
  const errorMessage = document.getElementById('errorMessage');

  let jdFileSelected = null;
  let resumeFilesSelected = [];
  let jdMode = 'file'; // 'file' or 'text'

  // Drag and drop helper helpers
  const preventDefaults = (e) => {
    e.preventDefault();
    e.stopPropagation();
  };

  ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
    jdDropZone.addEventListener(eventName, preventDefaults, false);
    resumeDropZone.addEventListener(eventName, preventDefaults, false);
  });

  // Highlight drop zones on drag over
  ['dragenter', 'dragover'].forEach(eventName => {
    jdDropZone.addEventListener(eventName, () => jdDropZone.classList.add('dragover'), false);
    resumeDropZone.addEventListener(eventName, () => resumeDropZone.classList.add('dragover'), false);
  });

  ['dragleave', 'drop'].forEach(eventName => {
    jdDropZone.addEventListener(eventName, () => jdDropZone.classList.remove('dragover'), false);
    resumeDropZone.addEventListener(eventName, () => resumeDropZone.classList.remove('dragover'), false);
  });

  // Handle drops
  jdDropZone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files.length > 0) {
      handleJdFile(files[0]);
    }
  });

  resumeDropZone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files.length > 0) {
      handleResumeFiles(files);
    }
  });

  // Handle file inputs change
  jdFileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
      handleJdFile(e.target.files[0]);
    }
  });

  resumeFileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
      handleResumeFiles(e.target.files);
    }
  });

  // Switch JD Modes (File vs Paste Text)
  window.switchJdMode = function(mode) {
    jdMode = mode;
    const jdFileZone = document.getElementById('jdFileZone');
    const jdTextZone = document.getElementById('jdTextZone');
    const jdFileBtn = document.getElementById('jdFileBtn');
    const jdTextBtn = document.getElementById('jdTextBtn');

    if (mode === 'file') {
      jdFileZone.style.display = 'block';
      jdTextZone.style.display = 'none';
      jdFileBtn.classList.add('active');
      jdTextBtn.classList.remove('active');
    } else {
      jdFileZone.style.display = 'none';
      jdTextZone.style.display = 'block';
      jdFileBtn.classList.remove('active');
      jdTextBtn.classList.add('active');
    }
  };

  // Process JD File
  function handleJdFile(file) {
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!['.pdf', '.docx', '.txt'].includes(ext)) {
      showToast(`Unsupported Job Description file type: ${ext}. Use PDF, DOCX, or TXT.`);
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      showToast('Job Description exceeds 10MB limit.');
      return;
    }
    jdFileSelected = file;
    jdFileName.innerText = `📄 ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
    jdFileName.style.display = 'inline-block';
  }

  // Process Resume Files
  function handleResumeFiles(files) {
    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      const ext = '.' + file.name.split('.').pop().toLowerCase();
      if (!['.pdf', '.docx'].includes(ext)) {
        showToast(`Unsupported Resume file type: ${file.name}. Only PDF and DOCX are allowed.`);
        continue;
      }
      if (file.size > 10 * 1024 * 1024) {
        showToast(`Resume "${file.name}" exceeds 10MB limit.`);
        continue;
      }
      // Avoid duplicates by name + size
      if (!resumeFilesSelected.some(f => f.name === file.name && f.size === file.size)) {
        resumeFilesSelected.push(file);
      }
    }
    renderResumeList();
  }

  // Render Resume Files List
  function renderResumeList() {
    resumeFileList.innerHTML = '';
    if (resumeFilesSelected.length > 0) {
      resumeCountBadge.innerText = `${resumeFilesSelected.length} resume(s) selected`;
      resumeCountBadge.style.display = 'inline-block';
      
      resumeFilesSelected.forEach((file, index) => {
        const li = document.createElement('li');
        li.className = 'file-item';
        
        const nameSpan = document.createElement('span');
        nameSpan.className = 'file-item-name';
        nameSpan.innerText = `👤 ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
        
        const removeBtn = document.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'file-item-remove';
        removeBtn.innerHTML = '×';
        removeBtn.onclick = () => {
          resumeFilesSelected.splice(index, 1);
          renderResumeList();
        };
        
        li.appendChild(nameSpan);
        li.appendChild(removeBtn);
        resumeFileList.appendChild(li);
      });
    } else {
      resumeCountBadge.style.display = 'none';
    }
  }

  // Form Submission & Progress stages animation
  analyzeForm.addEventListener('submit', async (e) => {
    e.preventDefault();

    // JD validation
    let jdToSend = null;
    if (jdMode === 'file') {
      if (!jdFileSelected) {
        showToast('Please upload a Job Description file.');
        return;
      }
      jdToSend = jdFileSelected;
    } else {
      const jdText = document.getElementById('jdTextArea').value.trim();
      if (!jdText) {
        showToast('Please paste a Job Description.');
        return;
      }
      // Create virtual text file
      jdToSend = new File([jdText], 'job_description.txt', { type: 'text/plain' });
    }

    // Resumes validation
    if (resumeFilesSelected.length === 0) {
      showToast('Please select at least one candidate resume.');
      return;
    }

    // Show Progress Overlay & Reset Progress bar
    const progressOverlay = document.getElementById('progressOverlay');
    const progressBar = document.getElementById('progressBar');
    const progressTitle = document.getElementById('progressTitle');
    const progressSub = document.getElementById('progressSub');
    
    progressOverlay.style.display = 'flex';
    progressBar.style.width = '0%';
    
    const stages = [
      document.getElementById('stage1'),
      document.getElementById('stage2'),
      document.getElementById('stage3'),
      document.getElementById('stage4')
    ];
    
    stages.forEach(st => {
      st.className = 'progress-stage';
      st.innerHTML = st.innerHTML.replace('⏳ ', '').replace('✅ ', '');
    });

    // Start animated progress steps
    let currentStage = 0;
    const progressStepDurations = [2500, 3500, 7000, 1500]; // milliseconds per stage (estimated)
    const stageTitles = [
      "Reading uploaded files...",
      "Extracting skills & context from JD...",
      "Matching & scoring candidates with AI...",
      "Sorting and ranking candidate matches..."
    ];

    function advanceProgress() {
      if (currentStage >= 4) return;
      
      // Update UI for active stage
      stages.forEach((st, idx) => {
        if (idx < currentStage) {
          st.className = 'progress-stage completed';
          if (!st.innerHTML.startsWith('✅ ')) st.innerHTML = '✅ ' + st.innerHTML;
        } else if (idx === currentStage) {
          st.className = 'progress-stage active';
          if (!st.innerHTML.startsWith('⏳ ')) st.innerHTML = '⏳ ' + st.innerHTML;
        } else {
          st.className = 'progress-stage';
        }
      });

      progressTitle.innerText = stageTitles[currentStage];
      
      // Increment progress bar percent
      let startPercent = (currentStage) * 25;
      let targetPercent = (currentStage + 1) * 25;
      let duration = progressStepDurations[currentStage];
      let stepTime = 50;
      let increments = duration / stepTime;
      let percentStep = 25 / increments;
      
      let p = startPercent;
      let interval = setInterval(() => {
        p += percentStep;
        if (p >= targetPercent) {
          p = targetPercent;
          clearInterval(interval);
          currentStage++;
          advanceProgress();
        }
        progressBar.style.style = `width: ${p}%`; // fallback
        progressBar.setAttribute('style', `width: ${p}%`);
      }, stepTime);
    }

    advanceProgress();

    // Prepare Multipart Form Data
    const formData = new FormData();
    formData.append('jd', jdToSend);
    resumeFilesSelected.forEach(file => {
      formData.append('resumes', file);
    });

    try {
      const response = await fetch('/api/v1/analyze', {
        method: 'POST',
        body: formData
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Failed to process files. Please try again.');
      }

      const result = await response.json();
      
      // Jump progress to 100% and redirect
      progressBar.setAttribute('style', 'width: 100%');
      stages.forEach(st => {
        st.className = 'progress-stage completed';
        if (!st.innerHTML.startsWith('✅ ')) st.innerHTML = '✅ ' + st.innerHTML;
      });
      progressTitle.innerText = 'Analysis complete!';
      progressSub.innerText = 'Redirecting you to results...';
      
      setTimeout(() => {
        window.location.href = `/results/${result.job_id}`;
      }, 800);

    } catch (err) {
      console.error(err);
      progressOverlay.style.display = 'none';
      showToast(err.message);
    }
  });

  // Display toast alerts
  function showToast(msg) {
    errorMessage.innerText = msg;
    errorToast.style.display = 'flex';
    setTimeout(() => {
      errorToast.style.display = 'none';
    }, 6000);
  }
}

// ============================================================================
// RESULTS PAGE & FILTER / SORT PIPELINE
// ============================================================================

async function loadResults(jobId) {
  const loadingDiv = document.getElementById('resultsLoading');
  const contentDiv = document.getElementById('resultsContent');
  const errorDiv = document.getElementById('resultsError');
  const errorMsg = document.getElementById('resultsErrorMsg');

  try {
    const response = await fetch(`/api/v1/jobs/${jobId}`);
    if (!response.ok) {
      throw new Error(`Job #${jobId} could not be loaded.`);
    }

    const jobData = await response.json();
    allCandidates = jobData.candidates;
    filteredCandidates = [...allCandidates];

    // Title / Meta
    document.getElementById('jobTitleDisplay').innerText = jobData.job_title;
    
    const formattedDate = new Date(jobData.created_at).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
    document.getElementById('resultsMeta').innerText = `Screened ${jobData.total_candidates} resumes on ${formattedDate}`;

    // Populates Stats Grid
    renderStatsGrid();

    // Renders the Candidate Table
    applyFilterAndSort();

    // Display page
    loadingDiv.style.display = 'none';
    contentDiv.style.display = 'block';

  } catch (err) {
    loadingDiv.style.display = 'none';
    errorMsg.innerText = err.message;
    errorDiv.style.display = 'block';
  }
}

function renderStatsGrid() {
  const grid = document.getElementById('statsGrid');
  grid.innerHTML = '';

  const total = allCandidates.length;
  const strong = allCandidates.filter(c => c.category === 'Strong Candidate').length;
  
  const sumScores = allCandidates.reduce((acc, curr) => acc + curr.final_score, 0);
  const avg = total > 0 ? (sumScores / total).toFixed(1) : 0;

  const stats = [
    { value: total, label: 'Resumes Processed' },
    { value: `${avg}%`, label: 'Average Score' },
    { value: strong, label: 'Strong Matches' }
  ];

  stats.forEach(st => {
    const card = document.createElement('div');
    card.className = 'stat-card';
    card.innerHTML = `
      <span class="stat-value">${st.value}</span>
      <span class="stat-label">${st.label}</span>
    `;
    grid.appendChild(card);
  });
}

// Handler functions for sorting & filtering
window.filterResults = function(btnElement, category) {
  // Toggle Active Buttons
  const filterBtns = document.querySelectorAll('.filter-btn');
  filterBtns.forEach(btn => btn.classList.remove('active'));
  btnElement.classList.add('active');

  currentFilter = category;
  applyFilterAndSort();
};

window.sortResults = function(sortCriteria) {
  currentSort = sortCriteria;
  applyFilterAndSort();
};

function applyFilterAndSort() {
  // 1. Filtering
  if (currentFilter === 'all') {
    filteredCandidates = [...allCandidates];
  } else {
    filteredCandidates = allCandidates.filter(c => c.category === currentFilter);
  }

  // 2. Sorting
  filteredCandidates.sort((a, b) => {
    if (currentSort === 'score') {
      return b.final_score - a.final_score; // High to low
    } else if (currentSort === 'name') {
      return a.name.localeCompare(b.name); // Alphabetical A-Z
    } else if (currentSort === 'experience') {
      const expA = a.years_experience || 0;
      const expB = b.years_experience || 0;
      return expB - expA; // High to low
    }
    return 0;
  });

  // 3. Render Table rows
  renderCandidatesTable();
}

function renderCandidatesTable() {
  const tbody = document.getElementById('candidatesBody');
  tbody.innerHTML = '';

  if (filteredCandidates.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" style="text-align: center; padding: 3rem; color: var(--text-muted);">
          No candidates match the selected filter.
        </td>
      </tr>
    `;
    return;
  }

  filteredCandidates.forEach((c, index) => {
    const tr = document.createElement('tr');
    
    // Assign proper rank position relative to score order
    const rank = c.rank || (index + 1);

    // Score Badge Class
    let scoreClass = 'low';
    if (c.final_score >= 75) scoreClass = 'high';
    else if (c.final_score >= 50) scoreClass = 'medium';

    // Category Class
    let catClass = 'weak';
    let catText = 'Weak';
    if (c.category === 'Strong Candidate') {
      catClass = 'strong';
      catText = 'Strong';
    } else if (c.category === 'Medium Candidate') {
      catClass = 'medium';
      catText = 'Medium';
    }

    // Top Missing Skill helper
    let missingSkillText = '<span class="skills-missing-cell none">None! 🎉</span>';
    if (c.skills_missing && c.skills_missing.length > 0) {
      missingSkillText = `<span>${c.skills_missing[0]}</span>`;
      if (c.skills_missing.length > 1) {
        missingSkillText += ` <span style="font-size:0.75rem;color:var(--text-muted);">+${c.skills_missing.length - 1} more</span>`;
      }
    }

    // Experience formatting
    const expText = c.years_experience !== null && c.years_experience !== undefined 
      ? `${c.years_experience} yr${c.years_experience === 1 ? '' : 's'}` 
      : 'N/A';

    tr.innerHTML = `
      <td style="font-weight: 700; color: var(--text-secondary); width: 60px;">#${rank}</td>
      <td>
        <div class="candidate-name-cell">
          <a href="/candidate/${c.id}" style="color: var(--text-primary); text-decoration: none;">${c.name}</a>
        </div>
        <div style="font-size: 0.8rem; color: var(--text-muted); max-width: 250px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
          ${c.current_role || c.resume_filename}
        </div>
      </td>
      <td>
        <span class="score-badge ${scoreClass}">${Math.round(c.final_score)}%</span>
      </td>
      <td>
        <span class="category-badge ${catClass}">${catText}</span>
      </td>
      <td class="skills-count-cell">${c.skills_matched.length} matched</td>
      <td class="skills-missing-cell">${missingSkillText}</td>
      <td style="font-weight: 500;">${expText}</td>
      <td>
        <a href="/candidate/${c.id}" class="btn btn-outline" style="padding: 0.35rem 0.75rem; font-size: 0.8rem; border-radius: 6px;">View Profile</a>
      </td>
    `;
    
    tbody.appendChild(tr);
  });
}

window.exportCSV = function() {
  if (allCandidates.length === 0) return;
  
  let csvContent = "data:text/csv;charset=utf-8,";
  csvContent += "Rank,Name,Email,Phone,Current Role,Score,Category,Experience,Skills Matched,Skills Missing,Resume Filename\n";

  allCandidates.forEach(c => {
    const matched = (c.skills_matched || []).join("; ");
    const missing = (c.skills_missing || []).join("; ");
    const row = [
      c.rank || 0,
      `"${c.name}"`,
      `"${c.email || ''}"`,
      `"${c.phone || ''}"`,
      `"${c.current_role || ''}"`,
      `${c.final_score}%`,
      `"${c.category}"`,
      c.years_experience !== null ? c.years_experience : 'N/A',
      `"${matched}"`,
      `"${missing}"`,
      `"${c.resume_filename}"`
    ].join(",");
    csvContent += row + "\n";
  });

  const encodedUri = encodeURI(csvContent);
  const link = document.createElement("a");
  link.setAttribute("href", encodedUri);
  
  const jobTitle = document.getElementById('jobTitleDisplay').innerText.replace(/[^a-z0-9]/gi, '_').toLowerCase();
  link.setAttribute("download", `candidate_ranking_${jobTitle}.csv`);
  document.body.appendChild(link);
  
  link.click();
  document.body.removeChild(link);
};

// ============================================================================
// CANDIDATE PROFILE & SVG ANIMATIONS
// ============================================================================

async function loadCandidateDetail(candidateId) {
  const loading = document.getElementById('detailLoading');
  const content = document.getElementById('detailContent');
  const errorDiv = document.getElementById('detailError');
  const errorMsg = document.getElementById('detailErrorMsg');

  try {
    const response = await fetch(`/api/v1/candidates/${candidateId}`);
    if (!response.ok) {
      throw new Error(`Candidate #${candidateId} could not be loaded.`);
    }

    const c = await response.json();

    // Set initials for avatar
    const initials = c.name
      .split(' ')
      .map(part => part[0])
      .slice(0, 2)
      .join('')
      .toUpperCase();
    document.getElementById('candidateAvatar').innerText = initials || '👤';

    // Core Data
    document.getElementById('candidateName').innerText = c.name;
    document.getElementById('candidateRole').innerText = c.current_role || 'Candidate';
    document.getElementById('candidateEmail').innerText = c.email ? `📧 ${c.email}` : '📧 No email';
    document.getElementById('candidatePhone').innerText = c.phone ? `📞 ${c.phone}` : '📞 No phone';
    
    document.getElementById('candidateExp').innerText = c.years_experience !== null 
      ? `💼 ${c.years_experience} yr${c.years_experience === 1 ? '' : 's'} exp` 
      : '💼 Exp not detected';
    
    document.getElementById('candidateEdu').innerText = c.education ? `🎓 ${c.education}` : '🎓 No education details';

    // Ranks/Badges
    const roundedScore = Math.round(c.final_score);
    document.getElementById('scoreValue').innerText = roundedScore;
    
    const catBadge = document.getElementById('categoryBadge');
    catBadge.innerText = c.category.replace(' Candidate', '');
    
    let catClass = 'weak';
    if (c.category === 'Strong Candidate') catClass = 'strong';
    else if (c.category === 'Medium Candidate') catClass = 'medium';
    catBadge.className = `category-badge-large ${catClass}`;

    document.getElementById('rankLabel').innerText = `Candidate Rank: #${c.rank}`;

    // SVG Circular Score Bar Animation
    setTimeout(() => {
      const fillCircle = document.getElementById('scoreFill');
      if (fillCircle) {
        // Circumference of radius 52 is 326.7
        const offset = 326.7 - (326.7 * c.final_score) / 100;
        fillCircle.setAttribute('style', `stroke-dashoffset: ${offset}`);
        
        // Dynamic color based on scores
        let strokeColor = '#ef4444'; // weak
        if (c.final_score >= 75) strokeColor = '#10b981'; // strong
        else if (c.final_score >= 50) strokeColor = '#f59e0b'; // medium
        fillCircle.style.stroke = strokeColor;
      }
    }, 100);

    // Score Breakdown Bars
    setTimeout(() => {
      const semBar = document.getElementById('semanticBar');
      const keyBar = document.getElementById('keywordBar');
      const finBar = document.getElementById('finalBar');

      semBar.setAttribute('style', `width: ${c.semantic_score}%`);
      document.getElementById('semanticValue').innerText = `${Math.round(c.semantic_score)}%`;

      keyBar.setAttribute('style', `width: ${c.keyword_score}%`);
      document.getElementById('keywordValue').innerText = `${Math.round(c.keyword_score)}%`;

      finBar.setAttribute('style', `width: ${c.final_score}%`);
      document.getElementById('finalValue').innerText = `${Math.round(c.final_score)}%`;
    }, 200);

    // AI Reasoning Block
    document.getElementById('reasoningBlock').innerText = c.llm_reasoning;

    // Skill Tags Column Matching
    const matchedDiv = document.getElementById('matchedSkills');
    matchedDiv.innerHTML = '';
    if (c.skills_matched.length > 0) {
      c.skills_matched.forEach(skill => {
        const tag = document.createElement('span');
        tag.className = 'skill-tag matched';
        tag.innerText = skill;
        matchedDiv.appendChild(tag);
      });
    } else {
      matchedDiv.innerHTML = '<span style="color:var(--text-muted); font-size:0.9rem;">None detected</span>';
    }

    const missingDiv = document.getElementById('missingSkills');
    missingDiv.innerHTML = '';
    if (c.skills_missing.length > 0) {
      c.skills_missing.forEach(skill => {
        const tag = document.createElement('span');
        tag.className = 'skill-tag missing';
        tag.innerText = skill;
        missingDiv.appendChild(tag);
      });
    } else {
      missingDiv.innerHTML = '<span style="color:var(--secondary); font-size:0.9rem; font-weight:600;">Perfect match! None missing! 🎉</span>';
    }

    const allDiv = document.getElementById('allSkills');
    allDiv.innerHTML = '';
    if (c.extracted_skills && c.extracted_skills.length > 0) {
      c.extracted_skills.forEach(skill => {
        const tag = document.createElement('span');
        tag.className = 'skill-tag';
        tag.innerText = skill;
        allDiv.appendChild(tag);
      });
    } else {
      allDiv.innerHTML = '<span style="color:var(--text-muted); font-size:0.9rem;">None parsed</span>';
    }

    // Toggle screen views
    loading.style.display = 'none';
    content.style.display = 'block';

  } catch (err) {
    loading.style.display = 'none';
    errorMsg.innerText = err.message;
    errorDiv.style.display = 'block';
  }
}

// ============================================================================
// PAST JOBS MANAGEMENT
// ============================================================================

async function loadJobs() {
  const loading = document.getElementById('jobsLoading');
  const content = document.getElementById('jobsContent');
  const empty = document.getElementById('jobsEmpty');
  const errorDiv = document.getElementById('jobsError');
  const errorMsg = document.getElementById('jobsErrorMsg');

  try {
    const response = await fetch('/api/v1/jobs');
    if (!response.ok) {
      throw new Error('Could not retrieve historical job list.');
    }

    const jobs = await response.json();
    loading.style.display = 'none';

    if (jobs.length === 0) {
      empty.style.display = 'block';
      content.style.display = 'none';
      return;
    }

    const tbody = document.getElementById('jobsBody');
    tbody.innerHTML = '';

    jobs.forEach((job, index) => {
      const tr = document.createElement('tr');
      
      const dateFormatted = new Date(job.created_at).toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
      });

      // Status Badge Styling
      let statusClass = 'weak';
      if (job.status === 'completed') statusClass = 'strong';
      else if (job.status === 'processing') statusClass = 'medium';

      tr.innerHTML = `
        <td style="font-weight:700; color:var(--text-muted); width: 60px;">#${index + 1}</td>
        <td>
          <a href="${job.status === 'completed' ? `/results/${job.id}` : '#'}" class="candidate-name-cell" style="color:var(--text-primary); text-decoration:none; font-weight:600;">
            ${job.job_title}
          </a>
        </td>
        <td style="color:var(--text-secondary);">${dateFormatted}</td>
        <td>
          <span class="category-badge ${statusClass}">${job.status}</span>
        </td>
        <td style="font-weight:600;">${job.total_candidates} candidate(s)</td>
        <td>
          <div style="display:flex; gap:0.5rem;">
            ${job.status === 'completed' ? `<a href="/results/${job.id}" class="btn btn-outline" style="padding:0.35rem 0.75rem; font-size:0.8rem; border-radius:6px;">View</a>` : ''}
            <button onclick="confirmDeleteJob(${job.id})" class="btn btn-outline" style="padding:0.35rem 0.75rem; font-size:0.8rem; border-radius:6px; color:var(--danger); border-color:rgba(239,68,68,0.2);">Delete</button>
          </div>
        </td>
      `;
      tbody.appendChild(tr);
    });

    content.style.display = 'block';
    empty.style.display = 'none';

  } catch (err) {
    loading.style.display = 'none';
    errorMsg.innerText = err.message;
    errorDiv.style.display = 'block';
  }
}

window.confirmDeleteJob = function(jobId) {
  jobIdToDelete = jobId;
  document.getElementById('deleteModal').style.display = 'flex';
};

window.closeDeleteModal = function() {
  document.getElementById('deleteModal').style.display = 'none';
  jobIdToDelete = null;
};

// Set up confirm action for modal delete button
document.addEventListener('DOMContentLoaded', () => {
  const confirmBtn = document.getElementById('confirmDeleteBtn');
  if (confirmBtn) {
    confirmBtn.addEventListener('click', async () => {
      if (jobIdToDelete === null) return;

      try {
        const response = await fetch(`/api/v1/jobs/${jobIdToDelete}`, {
          method: 'DELETE'
        });

        if (!response.ok) {
          throw new Error('Failed to delete job.');
        }

        // Close modal and refresh list
        closeDeleteModal();
        loadJobs();

      } catch (err) {
        alert(err.message);
        closeDeleteModal();
      }
    });
  }
});
