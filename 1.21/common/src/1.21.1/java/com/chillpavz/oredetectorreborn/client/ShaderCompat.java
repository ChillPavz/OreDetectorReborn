/*
 * This file is part of Ore Detector Reborn.
 * Copyright (c) 2026 chillpavz
 *
 * SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
 *
 * Licensed under the PolyForm Shield License 1.0.0. You may use, modify and
 * redistribute this file for any purpose EXCEPT providing a product that competes
 * with Ore Detector Reborn. See LICENSE, or
 * <https://polyformproject.org/licenses/shield/1.0.0>.
 *
 * Required Notice: Copyright chillpavz (https://github.com/ChillPavz/OreDetectorReborn)
 *
 * Portions descend from Ore Detector by restonic4, MIT licensed. See NOTICE.
 */
package com.chillpavz.oredetectorreborn.client;

import java.lang.reflect.Method;

import com.chillpavz.oredetectorreborn.Constants;

/**
 * What the scan highlight can and cannot do while a shaderpack is running.
 *
 * <p>On 1.21.1 the highlight is drawn by {@link XRayRenderer} with the depth test off. A shaderpack
 * takes over how the world is drawn and composited, so whether that pass survives is the pack's
 * business, and on the versions that use gizmos it does not. That is not ours to fix.
 *
 * <p>So this class does the one thing that IS ours: it reports whether a shaderpack is running, so
 * the goggles can say in their tooltip why they are not drawing through rock rather than looking
 * broken. (Later versions also register a render pipeline with Iris here; 1.21.1 has no render
 * pipelines, so there is nothing to register.)
 *
 * <p>Entirely reflective, so there is no compile dependency on Iris and no client-only class in
 * this file. That second part is load bearing: {@link ScanHighlight} calls into here, and the
 * NeoForge payload handler that references it is registered on a dedicated server too.
 */
public final class ShaderCompat {

    private static final String IRIS_API = "net.irisshaders.iris.api.v0.IrisApi";
    /** Untextured coloured geometry, which is what a filled debug box is. */

    private static volatile boolean shaderPackInUse;
    private static Object api;
    private static Method isShaderPackInUse;
    private static boolean resolved;

    private ShaderCompat() {
    }

    /** Cached so a tooltip can ask freely; refreshed once per client tick. */
    public static boolean shaderPackInUse() {
        return shaderPackInUse;
    }

    /** Re-reads Iris's state. Called from the client tick, where the cost is irrelevant. */
    public static void refresh() {
        Method method = resolve();
        if (method == null) {
            return;
        }
        try {
            shaderPackInUse = (Boolean) method.invoke(api);
        } catch (Throwable failure) {
            shaderPackInUse = false;
        }
    }

    private static Method resolve() {
        if (resolved) {
            return isShaderPackInUse;
        }
        resolved = true;
        try {
            Class<?> apiClass = Class.forName(IRIS_API);
            api = apiClass.getMethod("getInstance").invoke(null);
            isShaderPackInUse = apiClass.getMethod("isShaderPackInUse");
        } catch (Throwable absent) {
            // No Iris. Nothing to report and nothing to register.
            api = null;
            isShaderPackInUse = null;
        }
        return isShaderPackInUse;
    }
}
