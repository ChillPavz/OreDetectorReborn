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

import java.util.List;

import com.mojang.blaze3d.systems.RenderSystem;
import com.mojang.blaze3d.vertex.BufferBuilder;
import com.mojang.blaze3d.vertex.BufferUploader;
import com.mojang.blaze3d.vertex.DefaultVertexFormat;
import com.mojang.blaze3d.vertex.MeshData;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.blaze3d.vertex.Tesselator;
import com.mojang.blaze3d.vertex.VertexFormat;
import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.client.renderer.LevelRenderer;
import net.minecraft.util.FastColor;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import org.joml.Matrix4f;
import org.joml.Matrix4fStack;

/**
 * Draws {@link ScanHighlight#frame()} through the terrain. CLIENT ONLY: reached only from each
 * loader's world render hook.
 *
 * <p>1.21.1 has no gizmos, so this is the always-on-top pass done by hand: translucent fills, then
 * outlines, both with the depth test off and without writing depth, so nothing the world draws can
 * hide them and they hide nothing the world draws later. The FILLS cull back faces, as vanilla's
 * filled-box render type does; without that, every translucent face is drawn twice and a few boxes
 * in a row turn solid. The OUTLINES must not be culled, as vanilla's lines render type is not: the
 * lines shader draws each line as a screen-space quad, and culling drops the ones that happen to
 * face away, which took out whole edges of every box.
 *
 * <p>It sets every piece of shader state it depends on and puts it back afterwards: no fog (the
 * outline shader applies fog, and an overlay drawn through rock should not fade with distance or
 * weather) and a neutral shader colour, so nothing another mod leaves behind can tint it.
 *
 * <p>It depends on no ambient matrix state. The loaders call it at different points of the level
 * render (Fabric at the very end, after vanilla has already taken the camera rotation back off
 * the model-view stack), so the caller passes the view rotation it was given and this bakes it
 * into the vertices, with the model-view matrix held at identity for the draw. Positions are made
 * camera-relative in double precision first, as vanilla does, so boxes do not jitter far from the
 * origin.
 */
public final class XRayRenderer {

    private XRayRenderer() {
    }

    /**
     * Draws this frame's boxes.
     *
     * @param view   the camera's view rotation for this frame (the level render's model-view)
     * @param camera the camera position
     */
    public static void render(Matrix4f view, Vec3 camera) {
        List<ScanHighlight.Box> boxes = ScanHighlight.frame();
        if (boxes.isEmpty()) {
            return;
        }
        float fogStart = RenderSystem.getShaderFogStart();
        float[] shaderColor = RenderSystem.getShaderColor().clone();
        Matrix4fStack modelView = RenderSystem.getModelViewStack();
        modelView.pushMatrix();
        modelView.identity();
        RenderSystem.applyModelViewMatrix();
        try {
            PoseStack pose = new PoseStack();
            pose.mulPose(view);

            RenderSystem.enableBlend();
            RenderSystem.defaultBlendFunc();
            RenderSystem.disableDepthTest();
            RenderSystem.depthMask(false);
            RenderSystem.setShaderFogStart(Float.MAX_VALUE);
            RenderSystem.setShaderColor(1.0F, 1.0F, 1.0F, 1.0F);

            drawFills(pose, boxes, camera);
            drawOutlines(pose, boxes, camera);
        } catch (Throwable failure) {
            // Degrade, never crash: this runs every frame, so a throw here would be a crash loop.
            ScanHighlight.disable(failure);
        } finally {
            RenderSystem.setShaderColor(shaderColor[0], shaderColor[1], shaderColor[2], shaderColor[3]);
            RenderSystem.setShaderFogStart(fogStart);
            RenderSystem.lineWidth(1.0F);
            RenderSystem.enableCull();
            RenderSystem.depthMask(true);
            RenderSystem.enableDepthTest();
            RenderSystem.disableBlend();
            modelView.popMatrix();
            RenderSystem.applyModelViewMatrix();
        }
    }

    private static void drawFills(PoseStack pose, List<ScanHighlight.Box> boxes, Vec3 camera) {
        RenderSystem.enableCull();
        RenderSystem.setShader(GameRenderer::getPositionColorShader);
        BufferBuilder buffer = Tesselator.getInstance()
                .begin(VertexFormat.Mode.TRIANGLE_STRIP, DefaultVertexFormat.POSITION_COLOR);
        boolean any = false;
        for (ScanHighlight.Box box : boxes) {
            int fill = box.fillArgb();
            if (FastColor.ARGB32.alpha(fill) == 0) {
                continue;
            }
            AABB b = box.bounds().move(-camera.x, -camera.y, -camera.z);
            // The chained form is one strip for every box, joined by degenerate triangles, which
            // is how vanilla's own debug renderers fill boxes.
            LevelRenderer.addChainedFilledBoxVertices(pose, buffer, b.minX, b.minY, b.minZ,
                    b.maxX, b.maxY, b.maxZ, red(fill), green(fill), blue(fill), alpha(fill));
            any = true;
        }
        MeshData mesh = buffer.build();
        if (mesh != null && any) {
            BufferUploader.drawWithShader(mesh);
        } else if (mesh != null) {
            mesh.close();
        }
    }

    private static void drawOutlines(PoseStack pose, List<ScanHighlight.Box> boxes, Vec3 camera) {
        RenderSystem.disableCull();
        RenderSystem.setShader(GameRenderer::getRendertypeLinesShader);
        // One width per batch: the lines shader reads it as a uniform. Boxes are grouped by width
        // so the volume's heavier stroke and the ore boxes' lighter one both come out right.
        for (float width : new java.util.LinkedHashSet<>(
                boxes.stream().map(ScanHighlight.Box::strokeWidth).toList())) {
            RenderSystem.lineWidth(width);
            BufferBuilder buffer = Tesselator.getInstance()
                    .begin(VertexFormat.Mode.LINES, DefaultVertexFormat.POSITION_COLOR_NORMAL);
            for (ScanHighlight.Box box : boxes) {
                int stroke = box.strokeArgb();
                if (box.strokeWidth() != width || FastColor.ARGB32.alpha(stroke) == 0) {
                    continue;
                }
                AABB b = box.bounds().move(-camera.x, -camera.y, -camera.z);
                LevelRenderer.renderLineBox(pose, buffer, b, red(stroke), green(stroke),
                        blue(stroke), alpha(stroke));
            }
            MeshData mesh = buffer.build();
            if (mesh != null) {
                BufferUploader.drawWithShader(mesh);
            }
        }
    }

    private static float red(int argb) {
        return FastColor.ARGB32.red(argb) / 255.0F;
    }

    private static float green(int argb) {
        return FastColor.ARGB32.green(argb) / 255.0F;
    }

    private static float blue(int argb) {
        return FastColor.ARGB32.blue(argb) / 255.0F;
    }

    private static float alpha(int argb) {
        return FastColor.ARGB32.alpha(argb) / 255.0F;
    }
}
