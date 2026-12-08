package com.s3hive.app.ui.components

import android.view.HapticFeedbackConstants
import androidx.compose.foundation.clickable
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.Role

@Composable
internal fun withTapFeedback(onClick: () -> Unit): () -> Unit {
    val view = LocalView.current
    return {
        view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        onClick()
    }
}

@Composable
internal fun Modifier.feedbackClickable(onClick: () -> Unit): Modifier =
    clickable(role = Role.Button, onClick = withTapFeedback(onClick))
